"""
version: 3
path: tests/server/unit/test_merge.py
project: AyFondation/AyTranscriptor
requirements: TR-TEC-130, TR-TEC-140, TR-TEC-150, TR-TEC-530, TR-TEC-540, TR-TEC-550, TR-FUN-140,
  TR-FUN-320
Description: the pure logic of the pipeline — speaker-count hint, alignment without loss,
             consistent times, suspicious segments flagged, overlap regions, speaker
             assignment, zones and speaker numbering — with property tests for the data rules.
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.server.models.speech import AsrSegment, AsrWord, SpeakerCount, Turn
from app.server.models.transcript import PALETTE
from app.server.pipeline.merge import (
    SUSPECT_PROBABILITY,
    Timed,
    consistent,
    merge,
    overlap_regions,
    recognised_words,
    speaker_count,
)

pytestmark = pytest.mark.unit


def _segment(
    *words: tuple[str, float, float, float], ratio: float = 1.5, logprob: float = -0.2
) -> AsrSegment:
    return AsrSegment(
        "".join(w for w, *_ in words),
        words[0][1],
        words[-1][2],
        ratio,
        logprob,
        tuple(AsrWord(*w) for w in words),
    )


@pytest.mark.req("TR-FUN-140.3", "TR-TEC-140.1")
@pytest.mark.parametrize(
    ("hint", "count"),
    [
        ("?", SpeakerCount()),
        ("2", SpeakerCount(exact=2)),
        ("4", SpeakerCount(exact=4)),
        ("5+", SpeakerCount(minimum=5)),
    ],
)
def test_speaker_count_hint(hint: str, count: SpeakerCount) -> None:
    assert speaker_count(hint) == count


@pytest.mark.req("TR-TEC-130.2")
def test_an_unaligned_word_keeps_its_recognition_times() -> None:
    segment = _segment((" Bonjour", 0.0, 0.5, 0.9), (" toi", 0.6, 1.0, 0.8))
    words = recognised_words([segment], [(0.05, 0.45), None])
    assert [(w.w, w.s, w.e) for w in words] == [("Bonjour", 0.05, 0.45), ("toi", 0.6, 1.0)]


@pytest.mark.req("TR-TEC-530.2")
@pytest.mark.parametrize(
    ("ratio", "logprob", "capped"), [(2.5, -0.2, True), (1.5, -1.1, True), (2.4, -1.0, False)]
)
def test_words_of_suspicious_segments_are_capped(
    ratio: float, logprob: float, capped: bool
) -> None:
    words = recognised_words([_segment((" mot", 0.0, 0.5, 0.95), ratio=ratio, logprob=logprob)], [])
    assert words[0].p == (SUSPECT_PROBABILITY if capped else 0.95)


@pytest.mark.req("TR-TEC-150.2")
def test_overlap_regions_are_where_two_speakers_talk() -> None:
    turns = [Turn("A", 0, 5), Turn("B", 4, 8), Turn("A", 7, 9), Turn("A", 10, 11)]
    assert overlap_regions(turns) == [(4, 5), (7, 8)]


@pytest.mark.req("TR-TEC-150.1", "TR-TEC-150.4")
def test_each_word_goes_to_the_speaker_it_overlaps_most_or_the_nearest() -> None:
    words = [Timed("a", 0.0, 1.0, 0.9), Timed("b", 1.6, 2.4, 0.9), Timed("c", 5.0, 5.2, 0.9)]
    exclusive = [Turn("X", 0.0, 1.8), Turn("Y", 1.8, 3.0)]  # "c" overlaps nothing: nearest Y
    speakers, merged = merge(words, exclusive, [])
    assert [w.spk for w in merged] == ["S0", "S1", "S1"]
    assert [(s.id, s.name, s.color) for s in speakers] == [
        ("S0", "Voix 1", PALETTE[0]),
        ("S1", "Voix 2", PALETTE[1]),
    ]


@pytest.mark.req("TR-TEC-150.4", "TR-FUN-320.1")
def test_speakers_are_numbered_by_first_appearance_and_coloured_from_the_palette() -> None:
    labels = [f"L{n}" for n in range(9, -1, -1)]
    exclusive = [Turn(label, n, n + 1) for n, label in enumerate(labels)]
    words = [Timed(str(n), n + 0.2, n + 0.8, 1.0) for n in range(10)]
    speakers, merged = merge(words, exclusive, [])
    assert [w.spk for w in merged] == [f"S{n}" for n in range(10)]
    assert [s.color for s in speakers[:8]] == list(PALETTE)
    assert speakers[9].name == "Voix 10"


@pytest.mark.req("TR-TEC-150.4")
def test_speakers_are_named_in_the_language_of_the_interface() -> None:
    exclusive = [Turn("A", 0, 1), Turn("B", 1, 2)]
    words = [Timed("Hello", 0.2, 0.8, 1.0), Timed("Hi", 1.2, 1.8, 1.0)]
    assert [s.name for s in merge(words, exclusive, [], "en")[0]] == ["Voice 1", "Voice 2"]
    assert [s.name for s in merge(words, exclusive, [], "fr")[0]] == ["Voix 1", "Voix 2"]


@pytest.mark.req("TR-TEC-150.2")
def test_zones_are_numbered_per_contiguous_run_in_time_order() -> None:
    words = [
        Timed("a", 0, 1, 1),
        Timed("b", 1.2, 2, 1),
        Timed("c", 2.1, 3, 1),
        Timed("d", 4.1, 4.9, 1),
        Timed("e", 6, 7, 1),
    ]
    regions = [(0.9, 2.0), (4.0, 5.0)]  # "a" is 10 % inside: not in the zone
    _, merged = merge(words, [Turn("A", 0, 7)], regions)
    assert [w.ov for w in merged] == [None, 1, None, 2, None]


@pytest.mark.req("TR-TEC-150.2")
def test_a_word_half_inside_a_region_is_in_it() -> None:
    _, merged = merge(
        [Timed("a", 0.0, 1.0, 1), Timed("b", 2.0, 2.0, 1)], [Turn("A", 0, 3)], [(0.5, 2.5)]
    )
    assert [w.ov for w in merged] == [1, 1]


_times = st.floats(0, 100, allow_nan=False)
_asr_words = st.lists(
    st.tuples(st.text(min_size=1, max_size=5), _times, _times, st.floats(0, 1)), max_size=30
)


@pytest.mark.req("TR-TEC-540.1", "TR-TEC-150.3")
@given(
    _asr_words,
    st.lists(st.one_of(st.none(), st.tuples(_times, _times)), max_size=30),
    st.lists(st.tuples(st.sampled_from("ABC"), _times, _times), max_size=8),
)
def test_alignment_and_merge_keep_the_same_words(
    raw: list[tuple[str, float, float, float]],
    aligned: list[tuple[float, float] | None],
    turns: list[tuple[str, float, float]],
) -> None:
    segment = AsrSegment("", 0, 0, 1, 0, tuple(AsrWord(" " + w, s, e, p) for w, s, e, p in raw))
    timed = consistent(recognised_words([segment], aligned), 100.0)
    exclusive = [Turn(who, min(a, b), max(a, b)) for who, a, b in turns]
    _, merged = merge(timed, exclusive, overlap_regions(exclusive))
    assert [w.w for w in merged] == [w.strip() for w, *_ in raw]
    assert [w.id for w in merged] == list(range(len(raw)))


@pytest.mark.req("TR-TEC-550.1")
@given(st.lists(st.tuples(_times, _times), max_size=30), st.floats(0.1, 100))
def test_times_are_consistent_after_every_stage(
    times: list[tuple[float, float]], duration: float
) -> None:
    words = consistent([Timed("x", s, e, 0.5) for s, e in times], duration)
    _, merged = merge(words, [Turn("A", 0, duration)], [])
    starts = [w.s for w in merged]
    assert all(0 <= w.s <= w.e <= duration + 0.001 for w in merged)
    assert starts == sorted(starts)
