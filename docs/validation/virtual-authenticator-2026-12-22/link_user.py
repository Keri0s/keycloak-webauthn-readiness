# Liên kết user Keycloak tổng hợp với user Django không có mật khẩu (theo README Bước 8.4).
# Chạy qua manage.py shell với biến môi trường LINK_USERNAME, LINK_SUBJECT (UUID user trên Keycloak).
import os
import re
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import transaction
from authn.models import ExternalIdentity

username = os.environ["LINK_USERNAME"]
subject = os.environ["LINK_SUBJECT"].strip()
assert re.fullmatch(r"lab-user-\d{2}", username), "Chỉ cho phép tài khoản tổng hợp lab-user-NN"
assert re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", subject), "Subject phải là UUID"
User = get_user_model()
with transaction.atomic():
    user, created = User.objects.get_or_create(username=username, defaults={"password": make_password(None)})
    identity, _ = ExternalIdentity.objects.get_or_create(issuer=settings.OIDC_ISSUER, subject=subject, defaults={"user": user})
    if identity.user_id != user.pk:
        raise ValueError("Subject đã liên kết với user Django khác.")
    if user.has_usable_password():
        user.set_unusable_password()
        user.save(update_fields=["password"])
print("Linked:", user.username, "created" if created else "existing", identity.issuer, identity.subject,
      "usable_password=", user.has_usable_password())
