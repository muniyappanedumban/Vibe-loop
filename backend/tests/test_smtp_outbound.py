"""L1524: the real SMTP send path refuses a host inside our network or this machine, before any connection (not only the admin test)."""
import pytest
from app.providers import smtp

@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "169.254.169.254", "10.0.0.5"])
def test_inside_hosts_are_refused_on_every_send(host):
    with pytest.raises(ConnectionRefusedError, match="SMTP host refused"):
        with smtp.connect({"host": host, "port": 587, "tls": True}, timeout=1): pass
