import io
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

import numpy as np

from app.analysis.classify import Vectors
from app.analysis.results import Analysis, Key, Levels
from app.analysis.taxonomy import TAXONOMY
from tools.labeled_sounds import LabeledSound, WebFile, read_list
from tools.score_tags import Result, Tally, score, score_categories

VECTOR: Vectors = np.zeros(1, dtype=np.float32)


def result(sound: LabeledSound, analysis: Analysis) -> Result:
    return Result(sound, {}, analysis, analysis)


def labeled(
    category: str | None = None,
    sub_category: str | None = None,
    bpm: float | None = None,
    key: str | None = None,
) -> LabeledSound:
    return LabeledSound("test", "fsd50k", "a.wav", "a", category, sub_category, bpm, key)


def found(
    category: str | None = None,
    sub_category: str | None = None,
    bpm: float | None = None,
    key: Key | None = None,
) -> Analysis:
    levels = Levels(None, None, 0, 0)
    return Analysis(category, sub_category, 0.5, "loop", bpm, None, key, levels, VECTOR)


def test_scores_count_right_wrong_and_empty_answers() -> None:
    results = [
        result(labeled("Drums", "Kick"), found("Drums", "Kick")),
        result(labeled("Drums", "Kick"), found("Drums", None)),
        result(labeled("Drums", "Kick"), found("Bass", "808/Sub")),
        result(labeled("Guitar"), found(None)),
        result(labeled(bpm=120), found(bpm=120.9)),
        result(labeled(bpm=120), found(bpm=60)),
        result(labeled(key="A minor"), found(key=Key("A", "minor", 0.9))),
        result(labeled(key="A minor"), found(key=Key("A", "major", 0.9))),
    ]
    assert score(results, lambda r: r.from_audio)[:4] == [
        "Main category: 50% right (2 of 4), 1 wrong, 1 left empty",
        "Exact type: 33% right (1 of 3), 1 wrong, 1 left empty",
        "Tempo within 1 BPM: 50% right (1 of 2), 1 wrong, 0 left empty",
        "Key: 50% right (1 of 2), 1 wrong, 0 left empty",
    ]


def test_precision_and_recall_per_category() -> None:
    pairs = [("Bass", "Bass"), ("Drums", "Bass"), ("Drums", "Drums"), ("Drums", None)]
    assert score_categories(pairs) == [
        "Bass: precision 50% (1 of 2), recall 100% (1 of 1)",
        "Drums: precision 100% (1 of 1), recall 33% (1 of 3)",
    ]


def test_nothing_to_score() -> None:
    assert str(Tally.of([])) == "- right (0 of 0), 0 wrong, 0 left empty"


def test_the_list_has_enough_sounds_and_known_labels() -> None:
    sounds = read_list()
    assert len(sounds) >= 200
    assert len({(sound.collection, sound.file) for sound in sounds}) == len(sounds)
    for sound in sounds:
        if sound.category is None:
            assert sound.sub_category is None, sound
        else:
            # A shout is a vocal, but none of its types.
            types = TAXONOMY[sound.category]
            assert sound.sub_category in (*types, None), sound


def test_reads_one_file_from_an_archive_on_the_web(tmp_path: Path) -> None:
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("big.wav", b"0" * 50_000)
        output.writestr("wanted.wav", b"sound")
    content = archive.getvalue()
    sent: list[int] = []

    class Server(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            first, last = self.headers["Range"].removeprefix("bytes=").split("-")
            data = content[int(first) : int(last) + 1]
            sent.append(len(data))
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {first}-{last}/{len(content)}")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_: object) -> None:
            pass

    with HTTPServer(("127.0.0.1", 0), Server) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        web_file = WebFile(f"http://127.0.0.1:{server.server_port}/archive.zip")
        with zipfile.ZipFile(io.BufferedReader(web_file, 1000)) as opened:
            assert opened.read("wanted.wav") == b"sound"
        server.shutdown()
    assert sum(sent) < 10_000
