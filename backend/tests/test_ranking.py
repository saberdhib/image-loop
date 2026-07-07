import uuid

from app.services.ranking import Hit, fuse

VID = uuid.uuid4()


def test_fuse_merges_overlapping_modalities():
    visual = [Hit(video_id=VID, start_s=10, end_s=15, similarity=0.9, thumbnail_key="t.jpg")]
    transcript = [Hit(video_id=VID, start_s=11, end_s=17, similarity=0.7, text="hello world")]

    out = fuse(visual, transcript, w_visual=0.5, w_transcript=0.5, merge_window_s=4.0, top_k=10)

    assert len(out) == 1
    r = out[0]
    # combined score = (0.5*0.9 + 0.5*0.7) / 1.0
    assert abs(r.score - 0.8) < 1e-6
    assert r.snippet_transcript == "hello world"
    assert r.thumbnail_key == "t.jpg"
    assert r.start_s == 10 and r.end_s == 17


def test_fuse_keeps_distant_hits_separate():
    visual = [
        Hit(video_id=VID, start_s=0, end_s=5, similarity=0.8, thumbnail_key="a.jpg"),
        Hit(video_id=VID, start_s=100, end_s=105, similarity=0.6, thumbnail_key="b.jpg"),
    ]
    out = fuse(visual, [], w_visual=1.0, w_transcript=0.0, merge_window_s=4.0, top_k=10)
    assert len(out) == 2
    # sorted by score desc
    assert out[0].score >= out[1].score


def test_weights_are_normalised():
    visual = [Hit(video_id=VID, start_s=0, end_s=5, similarity=1.0, thumbnail_key="a.jpg")]
    transcript = [Hit(video_id=VID, start_s=0, end_s=5, similarity=0.0, text="x")]
    out = fuse(visual, transcript, w_visual=3.0, w_transcript=1.0, merge_window_s=4.0, top_k=5)
    # (3*1 + 1*0)/4 = 0.75
    assert abs(out[0].score - 0.75) < 1e-6
