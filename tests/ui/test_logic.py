"""
version: 2
path: tests/ui/test_logic.py
project: AyFondation/AyTranscriptor
requirements: TR-FUN-310, TR-FUN-330, TR-FUN-450, TR-FUN-520, TR-FUN-530, TR-FUN-540,
  TR-FUN-730, TR-FUN-770
Description: the pure logic module of the UI (`app/ui/js/logic.js`), imported in the browser
             and called on small transcripts — rules the example does not show.
"""

from typing import Any

import pytest
from playwright.sync_api import Page

pytestmark = pytest.mark.unit


def run(page: Page, body: str) -> Any:
    """Runs `body` (JavaScript, `L` = the logic module, `t(...)` = a transcript) and returns
    its value."""
    page.goto("/")
    return page.evaluate(
        """async (body) => {
            const L = await import('/js/logic.js');
            const t = (words, speakers) => ({file: 'reunion.m4a', duration: 60,
                speakers: speakers || [{id: 'A', name: 'Ana', color: '#2563eb'},
                                       {id: 'B', name: 'Voix 2', color: '#e8590c'}],
                words: words.map(([id, w, s, e, spk, ov, p]) =>
                    ({id, w, s, e, spk, ov: ov || null, p: p === undefined ? 1 : p}))});
            return new Function('L', 't', body)(L, t);
        }""",
        body,
    )


@pytest.mark.req("TR-FUN-310.1")
def test_a_pause_of_two_and_a_half_seconds_starts_a_new_bubble(page: Page) -> None:
    starts = run(
        page,
        """return L.blocks(t([[0, 'a', 0, 1, 'A'], [1, 'b', 3.49, 4, 'A'],
                             [2, 'c', 6.5, 7, 'A'], [3, 'd', 7.1, 8, 'B']]).words)
               .map(b => b.s);""",
    )
    assert starts == [0, 6.5, 7.1]  # 2.49 s: same bubble; 2.5 s: new; speaker change: new


@pytest.mark.req("TR-FUN-330.1")
def test_an_overlap_zone_groups_words_by_speaker_in_order_of_first_appearance(
    page: Page,
) -> None:
    zone = run(
        page,
        """const [z] = L.blocks(t([[0, 'b1', 0, 1, 'B', 1], [1, 'a1', 0.2, 1, 'A', 1],
                                  [2, 'b2', 1, 2, 'B', 1]]).words);
           return [z.kind, z.s, z.e, z.groups.map(g => [g.spk, L.text(g.words)])];""",
    )
    assert zone == ["ov", 0, 2, [["B", "b1 b2"], ["A", "a1"]]]


@pytest.mark.req("TR-FUN-450.1", "TR-FUN-450.2")
def test_a_new_person_takes_the_smallest_free_number_and_a_free_colour(page: Page) -> None:
    added = run(
        page,
        """const tr = t([], [{id: 'A', name: 'Voix 1', color: '#2563eb'},
                             {id: 'C', name: 'Voix 3', color: '#16a34a'}]);
           L.addSpeaker(tr, 'N1'); L.addSpeaker(tr, 'N2');
           return tr.speakers.slice(2).map(s => [s.name, s.color]);""",
    )
    assert added == [["Voix 2", "#e8590c"], ["Voix 4", "#c026d3"]]


@pytest.mark.req("TR-FUN-520.1")
def test_words_that_are_not_one_passage_cannot_be_corrected_together(page: Page) -> None:
    result = run(
        page,
        """const tr = t([[0, 'a', 0, 1, 'A'], [1, 'b', 1, 2, 'A'], [2, 'c', 2, 3, 'A']]);
           return [L.passageIndexes(tr, [2, 0]), L.passageIndexes(tr, [1, 0])];""",
    )
    assert result == [None, [0, 1]]


@pytest.mark.req("TR-FUN-530.1", "TR-FUN-530.2")
def test_new_words_share_the_original_time_span_evenly(page: Page) -> None:
    words = run(
        page,
        """const tr = t([[0, 'a', 0, 1, 'A'], [1, 'b', 10, 10.5, 'B', 3, 0.4],
                        [2, 'c', 10.5, 13, 'A', 3]]);
           const r = L.correct(tr, [1, 2], ' un  deux trois ', 7);
           return [r, tr.words.map(w => [w.id, w.w, w.s, w.e, w.p, w.fx, w.spk, w.ov])];""",
    )
    assert words == [
        {"result": "corrected", "nextId": 10},
        [
            [0, "a", 0, 1, 1, None, "A", None],
            [7, "un", 10, 10.98, 1, 1, "B", 3],
            [8, "deux", 11, 11.98, 1, 1, "B", 3],
            [9, "trois", 12, 12.98, 1, 1, "B", 3],
        ],
    ]


@pytest.mark.req("TR-FUN-540.2")
def test_two_hundred_edits_can_be_undone_in_reverse_order(page: Page) -> None:
    names = run(
        page,
        """const tr = t([[0, 'a', 0, 1, 'A']]), h = new L.History();
           for (let i = 1; i <= 201; i++) { h.save(tr); tr.speakers[0].name = 'n' + i; }
           const seen = [];
           while (h.undo(tr)) seen.push(tr.speakers[0].name);
           return [seen.length, seen[0], seen[198], seen[199]];""",
    )
    assert names == [200, "n200", "n2", "n1"]


@pytest.mark.req("TR-FUN-730.1", "TR-FUN-730.2", "TR-FUN-730.3")
def test_the_word_document_has_a_title_and_one_paragraph_per_bubble(page: Page) -> None:
    html = run(
        page,
        """return L.exportDoc(t([[0, 'Bon', 61, 62, 'A'], [1, 'jour', 62, 63, 'A', null, 0.3],
                               [2, 'oui', 70, 71, 'A', 4], [3, 'non', 70, 71, 'B', 4]]));""",
    )
    assert "<h1>Transcription : reunion.m4a</h1>" in html
    assert (
        '<p><b style="color:#2563eb">Ana</b> <span style="color:#888">[1:01]</span><br>'
        'Bon <span style="background:#ffe8a3">jour</span></p>'
    ) in html
    assert html.count("(en même temps)") == 2
    assert html.count("<p>") == 3


@pytest.mark.req("TR-FUN-770.1")
def test_export_file_names_derive_from_the_recording(page: Page) -> None:
    names = run(
        page,
        """return ['.docx', '.txt', '.srt', '.vtt', '.json']
                 .map(x => L.exportName('reunion.m4a', x));""",
    )
    assert names == [
        "reunion-transcription.docx",
        "reunion-transcription.txt",
        "reunion-transcription.srt",
        "reunion-transcription.vtt",
        "reunion-transcription.json",
    ]
