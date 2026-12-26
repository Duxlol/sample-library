"""Scores the automatic tags against sounds with known labels: `just eval`."""

import argparse
import logging
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import product
from pathlib import Path

from app.analysis.analyze import combine
from app.analysis.audio import Audio, load_audio
from app.analysis.classify import Classifier, Guess, Shares, Vectors, choose
from app.analysis.clues import Clues, read_clues
from app.analysis.model_files import CLAP_FILES, download_model
from app.analysis.results import Analysis
from app.settings import data_dir, model_dir
from tools.labeled_sounds import LabeledSound, fetch_sounds, read_list

BPM_TOLERANCE = 1
# With fewer sounds than this in the whole list, a score says little.
ENOUGH_SOUNDS = 10
CATEGORY_LIMITS = (0, 0.3, 0.35, 0.4, 0.45, 0.5, 0.6)
TYPE_LIMITS = (0, 0.3, 0.4, 0.5, 0.6, 0.7)


@dataclass(frozen=True)
class Result:
    sound: LabeledSound
    shares: Shares
    from_audio: Analysis
    with_name: Analysis


@dataclass(frozen=True)
class Tally:
    """How often an answer was right, wrong, or left empty."""

    right: int
    wrong: int
    empty: int

    @classmethod
    def of(cls, pairs: Iterable[tuple[object, object]]) -> "Tally":
        """Count pairs of the true value and the answer."""
        counts = Counter(
            "empty" if answer is None else "right" if answer == truth else "wrong"
            for truth, answer in pairs
        )
        return cls(counts["right"], counts["wrong"], counts["empty"])

    def __str__(self) -> str:
        total = self.right + self.wrong + self.empty
        return (
            f"{percent(self.right, total)} right ({self.right} of {total}), "
            f"{self.wrong} wrong, {self.empty} left empty"
        )


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "-"


def score(results: Sequence[Result], analysis_of: Callable[[Result], Analysis]) -> list[str]:
    """The main scores. A sound left empty counts as not right."""
    pairs = [(result.sound, analysis_of(result)) for result in results]
    category = Tally.of((s.category, a.category) for s, a in pairs if s.category)
    exact = Tally.of(
        (s.sub_category, a.sub_category if a.category == s.category else a.category)
        for s, a in pairs
        if s.sub_category
    )
    bpm = Tally.of((True, _bpm_matches(s.bpm, a.bpm)) for s, a in pairs if s.bpm)
    key = Tally.of((s.key, a.key and f"{a.key.root} {a.key.mode}") for s, a in pairs if s.key)
    # Everything in the loop collection is a loop.
    loop = Tally.of(
        ("loop", None if a.sample_type == "unknown" else a.sample_type)
        for s, a in pairs
        if s.collection == "loops"
    )
    return [
        f"Main category: {category}",
        f"Exact type: {exact}",
        f"Tempo within {BPM_TOLERANCE} BPM: {bpm}",
        f"Key: {key}",
        f"Loops recognized: {loop}",
    ]


def _bpm_matches(truth: float, answer: float | None) -> bool | None:
    return None if answer is None else abs(answer - truth) <= BPM_TOLERANCE


def score_categories(pairs: Sequence[tuple[str, str | None]]) -> list[str]:
    """Precision: how many tagged so are that. Recall: how many that are that were tagged so."""
    lines = []
    for name in sorted({truth for truth, _ in pairs}):
        tagged = sum(answer == name for _, answer in pairs)
        actual = sum(truth == name for truth, _ in pairs)
        right = sum(truth == answer == name for truth, answer in pairs)
        lines.append(
            f"{name}: precision {percent(right, tagged)} ({right} of {tagged}), "
            f"recall {percent(right, actual)} ({right} of {actual})"
        )
    return lines


def compare_limits(results: Sequence[Result]) -> list[str]:
    """What other confidence limits would do to the tags from the audio."""
    labeled = [result for result in results if result.sound.category]
    lines = []
    for category_limit, type_limit in product(CATEGORY_LIMITS, TYPE_LIMITS):
        guesses = [(r.sound, choose(r.shares, category_limit, type_limit)) for r in labeled]
        category = Tally.of((s.category, g.category) for s, g in guesses)
        exact = Tally.of(
            (s.sub_category, g.sub_category if g.category == s.category else g.category)
            for s, g in guesses
            if s.sub_category
        )
        lines.append(
            f"{category_limit:.2f} / {type_limit:.2f}: "
            f"category {category.right}/{category.wrong}/{category.empty}, "
            f"type {exact.right}/{exact.wrong}/{exact.empty}"
        )
    return lines


def list_mistakes(results: Sequence[Result]) -> list[str]:
    lines = []
    for result in results:
        sound, found = result.sound, result.from_audio
        truth = (sound.category, sound.sub_category)
        if sound.category and truth != (found.category, found.sub_category):
            answer = f"{found.category}/{found.sub_category} {found.category_confidence:.2f}"
            lines.append(f"{sound.category}/{sound.sub_category} -> {answer}: {sound.title}")
        if sound.bpm and not _bpm_matches(sound.bpm, found.bpm):
            lines.append(f"{sound.bpm:g} BPM -> {found.sample_type} {found.bpm}: {sound.title}")
        if sound.key and (found.key is None or f"{found.key.root} {found.key.mode}" != sound.key):
            answer = f"{found.key.root} {found.key.mode}" if found.key else "none"
            lines.append(f"{sound.key} -> {answer} ({found.category}): {sound.title}")
    return lines


def write_report(results: Sequence[Result]) -> list[tuple[str, list[str]]]:
    tune = [result for result in results if result.sound.split == "tune"]
    test = [result for result in results if result.sound.split == "test"]
    types = Counter(
        (result.sound.category, result.sound.sub_category)
        for result in results
        if result.sound.category
    )
    return [
        ("Final score, from the audio alone", score(test, lambda r: r.from_audio)),
        (
            "Final score per category, from the audio alone",
            score_categories(
                [(r.sound.category, r.from_audio.category) for r in test if r.sound.category]
            ),
        ),
        (
            "Final score, with the names too (some labels come from names, so this flatters)",
            score(test, lambda r: r.with_name),
        ),
        (
            f"Not proven, with fewer than {ENOUGH_SOUNDS} sounds",
            [f"{c}/{s}: {n}" for (c, s), n in sorted(types.items(), key=str) if n < ENOUGH_SOUNDS],
        ),
        ("Tuning half, from the audio alone", score(tune, lambda r: r.from_audio)),
        ("Tuning half, right/wrong/empty for each pair of limits", compare_limits(tune)),
        ("Tuning half, mistakes", list_mistakes(tune)),
    ]


def analyze(sound: LabeledSound, folder: Path, model: "Model") -> Result:
    audio = load_audio(sound.path_in(folder))
    vector = model.embed(audio)
    shares = model.classifier.shares(vector)
    guess: Guess = choose(shares)
    # The downloads have numbers for names. Another ending keeps this from looking for a .wav file.
    name = Path(sound.title.replace("/", " ")).stem + ".title"
    clues = read_clues(Path("sounds", name), Path("sounds"))
    from_audio = combine(Clues(), Clues(), guess, audio, vector)
    return Result(sound, shares, from_audio, combine(clues, clues, guess, audio, vector))


class Model:
    def __init__(self, folder: Path) -> None:
        # The rest of this file has to work without the optional model packages.
        from app.analysis.clap import ClapAudioModel, ClapTextModel

        self.classifier = Classifier(ClapTextModel(folder).embed_texts)
        self._clap = ClapAudioModel(folder)

    def embed(self, audio: Audio) -> Vectors:
        return self._clap.embed_audio(audio)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--github", action="store_true", help="also show the results on the GitHub job's page"
    )
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    folder = data_dir() / "labeled-sounds"
    sounds = read_list()
    logging.info("Downloading what is missing to %s", folder)
    fetch_sounds(sounds, folder)
    download_model(model_dir(), CLAP_FILES, lambda done, total: None)
    logging.info("Analyzing %d sounds", len(sounds))
    model = Model(model_dir())
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda sound: analyze(sound, folder, model), sounds))

    for title, lines in write_report(results):
        print(f"\n{title}\n" + "\n".join(f"  {line}" for line in lines))
        if options.github:
            text = "%0A".join(line.replace("%", "%25") for line in lines)
            print(f"::notice title={title.replace(',', ' -')}::{text}")


if __name__ == "__main__":
    main()
