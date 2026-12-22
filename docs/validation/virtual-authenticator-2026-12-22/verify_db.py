# Đối chiếu (chỉ đọc) kết quả virtual authenticator với DB app lab.
# Chạy qua manage.py shell, biến môi trường VA_RESULTS = đường dẫn results.json.
import json
import os
import sys
from datetime import datetime
from django.contrib.sessions.models import Session
from authn.evidence import reference
from authn.models import SessionBinding, SIDRevocationMarker

sys.stdout.reconfigure(encoding="utf-8")
res = json.load(open(os.environ["VA_RESULTS"], encoding="utf-8"))
start = datetime.fromisoformat(res["started_utc"].replace("Z", "+00:00"))
end = datetime.fromisoformat(res["finished_utc"].replace("Z", "+00:00"))
rows = (SessionBinding.objects.select_related("group", "user")
        .filter(user__username=res["user"], created_at__gte=start, created_at__lte=end).order_by("created_at"))
out = []
for b in rows:
    g = b.group
    out.append({
        "binding_created_utc": b.created_at.isoformat(),
        "session_ref": reference(g.issuer, g.client_id, g.sid),
        "subject_ref": reference(g.issuer, g.subject),
        "group_revoked_at": g.revoked_at and g.revoked_at.isoformat(),
        "binding_revoked_at": b.revoked_at and b.revoked_at.isoformat(),
        "sid_revoked_marker": SIDRevocationMarker.objects.filter(issuer=g.issuer, client_id=g.client_id, sid=g.sid).exists(),
        "django_session_still_exists": Session.objects.filter(session_key=b.session_key).exists(),
    })
login = res.get("login_evidence", {})
match = [o for o in out if o["session_ref"] == login.get("x_lab_session_ref")]
print(json.dumps({"bindings_in_window": out,
                  "login_header_matches_binding": bool(match),
                  "expected": "1 binding (lần đăng nhập passkey; lần đăng ký bị từ chối vì chưa liên kết) khớp X-Lab-Session-Ref, có marker thu hồi và Django session đã bị xóa sau đăng xuất"},
                 ensure_ascii=False, indent=2))
