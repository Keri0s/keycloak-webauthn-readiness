import socket, ssl, sys
from cryptography import x509
sys.stdout.reconfigure(encoding="utf-8")
ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
for host in ("auth.readiness.test","app.readiness.test"):
    with socket.create_connection(("127.0.0.1",9443),timeout=5) as s:
        with ctx.wrap_socket(s, server_hostname=host) as t:
            c = x509.load_der_x509_certificate(t.getpeercert(True))
            print(host, "| issuer:", c.issuer.rfc4514_string(), "| notBefore:", c.not_valid_before_utc, "| notAfter:", c.not_valid_after_utc)
for p in ("root.crt","intermediate.crt"):
    c = x509.load_pem_x509_certificate(open(r"infra/.runtime/caddy-data/caddy/pki/authorities/local/"+p,"rb").read())
    print(p, "| subject:", c.subject.rfc4514_string(), "| notAfter:", c.not_valid_after_utc)
