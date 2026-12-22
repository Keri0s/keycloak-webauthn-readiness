# Đếm số dòng các bảng app lab (chỉ đọc). Chạy qua manage.py shell.
import json
import sys
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from authn.models import ExternalIdentity, OIDCSessionGroup, SessionBinding, SIDRevocationMarker, LogoutReceipt

sys.stdout.reconfigure(encoding="utf-8")
counts = {
    "auth_user": get_user_model().objects.count(),
    "probe_users": get_user_model().objects.filter(username__startswith="probe-").count(),
    "django_session": Session.objects.count(),
    "external_identity": ExternalIdentity.objects.count(),
    "oidc_session_group": OIDCSessionGroup.objects.count(),
    "session_binding": SessionBinding.objects.count(),
    "sid_revocation_marker": SIDRevocationMarker.objects.count(),
    "logout_receipt": LogoutReceipt.objects.count(),
}
print("SNAPSHOT " + json.dumps(counts, ensure_ascii=False))
