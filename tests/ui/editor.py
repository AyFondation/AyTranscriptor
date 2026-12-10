"""
version: 3
path: tests/ui/editor.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-730, TR-FUN-190
Description: helpers of the browser tests — fake clock (the simulated processing and the
             player run on timers), a fake sound element driven by that clock (FAKE_AUDIO),
             example opened in the editor, files dropped or chosen, word selections, people
             bar and bubbles read back.

             The example (TR-FUN-160), French: 128 words (ids 0-127), speakers «Voix 1»-«Voix 4»,
             10 blocks — 9 bubbles and one overlap zone (ids 76-79 «Voix 2», 80-82 «Voix 3»),
             low-confidence words «capteur» (id 37), «incohérentes» (52), «température.» (63),
             «fournisseur,» (90); bubbles by word ids: 0-16, 17-41, 42-47, 48-63, 64-75, zone
             76-79 / 80-82, 83-97, 98-106, 107-115, 116-127. Its times are measured on its
             sound (TR-FUN-190) and change when the sound is built again: tests read them from
             example.json (START, END, DURATION, ZONE, clock(), longest()).
"""

import json
from typing import Any

from playwright.sync_api import Locator, Page, expect

from app.server.config import EXAMPLE_FILE

EXAMPLE = "exemple-reunion.m4a"
WORDS = 128
LOW = {"capteur": 37, "incohérentes": 52, "température.": 63, "fournisseur,": 90}
PROCESSING_MS = 5300 + 450 + 100  # simulated steps + opening delay + margin

_WORDS: list[dict[str, Any]] = json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))["fr"]["words"]
START: list[float] = [w["s"] for w in _WORDS]  # by word id
END: list[float] = [w["e"] for w in _WORDS]
DURATION: float = json.loads(EXAMPLE_FILE.read_text(encoding="utf-8"))["fr"]["duration"]
ZONE = (min(w["s"] for w in _WORDS if w["ov"]), max(w["e"] for w in _WORDS if w["ov"]))


def minutes(seconds: float) -> str:
    """`m:ss`, as the player shows a time."""
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


def clock(seconds: float) -> str:
    """The player's clock at `seconds` of the example."""
    return f"{minutes(seconds)} / {minutes(DURATION)}"


def longest(speaker: str) -> tuple[float, float]:
    """Start and end of the longest passage of a speaker (`S0`-`S3`) of the example."""
    runs: list[list[dict[str, Any]]] = []
    for w in _WORDS:
        if runs and (runs[-1][-1]["spk"], runs[-1][-1]["ov"]) == (w["spk"], w["ov"]):
            runs[-1].append(w)
        else:
            runs.append([w])
    spans = [(float(r[0]["s"]), float(r[-1]["e"])) for r in runs if r[0]["spk"] == speaker]
    return max(spans, key=lambda span: span[1] - span[0])


# Sound elements whose time follows the page's (fake) clock: a real one would play in real
# time, beside a clock the tests move by hand. Every element made is kept in `__sounds`.
FAKE_AUDIO = """
window.__sounds = [];
window.Audio = class extends EventTarget {
  constructor(src) {
    super();
    this.src = src || ''; this.preload = 'auto'; this.paused = true; this.onended = null;
    this._rate = 1; this._at = 0; this._from = null;
    window.__sounds.push(this);
  }
  get playbackRate() { return this._rate; }
  set playbackRate(v) {
    this._at = this.currentTime;
    if (this._from !== null) this._from = performance.now();
    this._rate = v;
  }
  get currentTime() {
    if (this._from === null) return this._at;
    return this._at + (performance.now() - this._from) / 1000 * this._rate;
  }
  set currentTime(v) { this._at = v; if (this._from !== null) this._from = performance.now(); }
  play() {
    this._at = this.currentTime;
    this._from = performance.now();
    this.paused = false;
    return Promise.resolve();
  }
  pause() { this._at = this.currentTime; this._from = null; this.paused = true; }
  load() {}
  removeAttribute(name) { if (name === 'src') this.src = ''; }
};
"""


def open_import(page: Page, sound: bool = False) -> None:
    """Fake clock installed, import screen shown; fake sound elements unless `sound`."""
    if not sound:
        page.add_init_script(FAKE_AUDIO)
    page.clock.install(time=0)
    page.goto("/")
    page.clock.pause_at(10_000)  # time moves only when a test says so
    expect(page.locator("#s-drop")).to_be_visible()


def open_example(page: Page) -> None:
    """Import screen, «Essayer avec un exemple», simulated processing run to its end."""
    open_import(page)
    page.get_by_role("button", name="Essayer avec un exemple").click()
    page.clock.run_for(PROCESSING_MS)
    expect(page.locator("#s-edit")).to_be_visible()


def tick(page: Page, ms: int = 50) -> None:
    """Let the page's timers run (toasts, deferred focus, selection handlers)."""
    page.clock.run_for(ms)


def drop_file(page: Page, name: str, mime: str = "", size: int = 1024) -> None:
    """A file dropped on the document, as a drag and drop from the desktop does."""
    page.evaluate(
        """([name, mime, size]) => {
            const data = new DataTransfer();
            data.items.add(new File([new Uint8Array(size)], name, {type: mime}));
            document.body.dispatchEvent(new DragEvent('drop', {dataTransfer: data, bubbles: true}));
        }""",
        [name, mime, size],
    )


def choose_file(page: Page, name: str, mime: str) -> None:
    """A file chosen through the file picker opened by the drop zone."""
    with page.expect_file_chooser() as chooser:
        page.locator("#drop").click()
    chooser.value.set_files({"name": name, "mimeType": mime, "buffer": b"\0" * 64})


def word(page: Page, word_id: int) -> Locator:
    return page.locator(f'.w[data-id="{word_id}"]')


def select_words(page: Page, first: int, last: int) -> None:
    """Mouse selection from word `first` to word `last` (inclusive), released."""
    page.evaluate(
        """([first, last]) => {
            const range = document.createRange();
            range.setStart(document.querySelector(`.w[data-id="${first}"]`).firstChild, 0);
            const end = document.querySelector(`.w[data-id="${last}"]`).firstChild;
            range.setEnd(end, end.length);
            getSelection().removeAllRanges();
            getSelection().addRange(range);
            document.querySelector('#tx').dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
        }""",
        [first, last],
    )
    tick(page, 10)


def chip(page: Page, name: str) -> Locator:
    """The people-bar chip whose name field holds `name`."""
    return page.locator(".chip").filter(has=page.locator(f'input[value="{name}"]'))


def chip_names(page: Page) -> list[str]:
    return [i.input_value() for i in page.locator(".chip .nm input").all()]


def passages(page: Page, name: str) -> str:
    return chip(page, name).locator("small").inner_text()


def bubble_speakers(page: Page) -> list[str]:
    """Speaker name of every bubble, in page order (overlap zones included)."""
    names: list[str] = page.evaluate(
        "[...document.querySelectorAll('#tx .b .who')].map(b => b.childNodes[1].textContent)"
    )
    return names


def bubble_texts(page: Page) -> list[str]:
    return page.locator("#tx .b p").all_inner_texts()


def rename(page: Page, old: str, new: str) -> None:
    """Type a new name in a chip and press Enter."""
    field = page.locator(f'.chip .nm input[value="{old}"]')
    field.fill(new)
    field.press("Enter")


def clock_text(page: Page) -> str:
    return page.locator("#clock").inner_text()


def toast(page: Page) -> Locator:
    return page.locator("#toast")
