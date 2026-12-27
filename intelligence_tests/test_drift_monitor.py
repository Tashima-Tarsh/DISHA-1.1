import datetime
import json
import pytest

from gl_engine.intelligence.drift_monitor import evaluate_monitor, handler


def test_normal_and_drifted_monitor_thresholds():
    normal = evaluate_monitor([[1., 2.], [2., 3.], [3., 4.]], [[1., 2.], [2., 3.], [3., 4.]])
    assert normal["alert_status"] == "NORMAL"
    drifted = evaluate_monitor([[1., 2.], [2., 3.], [3., 4.]], [[float(i), float(i)] for i in range(100, 150)])
    assert drifted["alert_status"] == "DRIFT_DETECTED"
    assert drifted["alerts"]


class Body:
    def __init__(self, data): self.data = data
    def read(self): return json.dumps(self.data).encode()


class S3:
    def __init__(self):
        self.objects = {}
    def get_object(self, Bucket, Key):
        return {"Body": Body(self.objects[Key])}
    def put_object(self, **kwargs):
        self.objects[kwargs["Key"]] = kwargs["Body"]


class SNS:
    def __init__(self): self.messages = []
    def publish(self, **kwargs): self.messages.append(kwargs)


def test_scheduled_handler_persists_report_and_alerts_on_drift():
    s3 = S3()
    s3.objects["gl_research/reference.json"] = [[1., 2.], [2., 3.], [3., 4.]]
    s3.objects["gl_research/candidate.json"] = [[float(i), float(i)] for i in range(100, 150)]
    sns = SNS()
    result = handler({"bucket": "bucket", "reference_key": "gl_research/reference.json",
                      "candidate_key": "gl_research/candidate.json", "sns_topic_arn": "arn:topic"},
                     None, s3=s3, sns=sns, now=datetime.datetime(2026, 12, 17, tzinfo=datetime.timezone.utc))
    assert result["status"] == "DRIFT_DETECTED"
    assert result["artifact_key"].startswith("gl_research/drift_monitors/20261217/")
    assert sns.messages


def test_drift_windows_use_distinct_chronological_first_innings():
    import io
    import zipfile
    from gl_engine.intelligence.drift_monitor import _match_windows
    with zipfile.ZipFile(io.BytesIO(), "w") as archive:
        for day in [4, 1, 3, 2]:
            archive.writestr(f"{day}.json", json.dumps({
                "info": {"gender": "male", "match_type": "T20", "overs": 20,
                         "dates": [f"2026-12-0{day}"]},
                "innings": [{"overs": [{"deliveries": [{"runs": {"total": day}}]}]}]}))
        ref, cand, meta = _match_windows(archive, size=2)
        assert [v[0] for v in ref + cand] == [1, 2, 3, 4]
        assert meta["reference_dates"][-1] < meta["candidate_dates"][0]
        with pytest.raises(ValueError):
            _match_windows(archive, size=3)
