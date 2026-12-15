"""Cross-provider BBL identity resolution using authoritative register IDs."""
import csv
import io


def _text(value):
    return str(value).strip() if value is not None and str(value).strip() else None


class IdentityRegistry:
    def __init__(self, people_csv, *, competition="Big Bash League"):
        if competition != "Big Bash League":
            raise ValueError("Men's BBL identity scope required")
        self.by_id, self.by_cricinfo = {}, {}
        ambiguous = set()
        for row in csv.DictReader(io.StringIO(people_csv.decode("utf-8-sig"))):
            pid = _text(row.get("identifier"))
            if not pid:
                continue
            record = {"cricsheet_id": pid, "name": row.get("unique_name") or row.get("name"),
                      "key_cricinfo": _text(row.get("key_cricinfo")), "key_cricinfo_2": _text(row.get("key_cricinfo_2"))}
            self.by_id[pid] = record
            for field in ("key_cricinfo", "key_cricinfo_2"):
                provider_id = record[field]
                if not provider_id:
                    continue
                if provider_id in self.by_cricinfo and self.by_cricinfo[provider_id] != pid:
                    ambiguous.add(provider_id)
                else:
                    self.by_cricinfo[provider_id] = pid
        for provider_id in ambiguous:
            self.by_cricinfo.pop(provider_id, None)
        self.ambiguous = ambiguous

    def resolve(self, *, cricsheet_id=None, provider_id=None, expected_name=None):
        if cricsheet_id is not None:
            record = self.by_id.get(str(cricsheet_id))
            if record is None:
                raise ValueError("Unknown canonical player ID")
            if provider_id is not None and str(provider_id) not in {record["key_cricinfo"], record["key_cricinfo_2"]}:
                raise ValueError("Provider/canonical identity mismatch")
            return {**record, "identity_evidence": "CRICSHEET_REGISTER_IDENTIFIER", "status": "RESOLVED"}
        if provider_id is None:
            raise ValueError("Canonical or provider player ID required")
        provider_id = str(provider_id)
        if provider_id in self.ambiguous:
            raise ValueError("Ambiguous provider identity")
        pid = self.by_cricinfo.get(provider_id)
        if pid is None:
            raise ValueError("Unresolved provider identity: " + provider_id)
        record = self.by_id[pid]
        if expected_name is not None:
            # Provider display name is preserved as an alias, never used as the
            # identity key or silently compared with a different scorecard name.
            record = {**record, "provider_display_name": expected_name}
        return {**record, "identity_evidence": "CRICSHEET_REGISTER_KEY_CRICINFO", "status": "RESOLVED"}
