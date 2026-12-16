import pytest

from opsagent.evaluation import normalize

cases = [
    # én regel hver
    ("nginx.service", "nginx"),
    ("  Nginx ", "nginx"),
    ("NGINX.SERVICE ", "nginx"),
    ("getty@tty1.service", "getty"),
    ("postgresql-16", "postgresql"),
    ("postgresql@16-main", "postgresql"),
    ("redis v7", "redis"),
    # må ikke ændres
    ("legacy-web", "legacy-web"),
    ("node-exporter", "node-exporter"),
    ("s3fs", "s3fs"),
    ("systemd-resolved", "systemd-resolved"),
    # tag stilling
    ("php8.2-fpm", "php8.2-fpm"),
    ("python3", "python3"),
    ("sshd", "sshd"),
    ("", ""),
]

@pytest.mark.parametrize("service,expected",cases)
def test_normalize(service, expected):
    assert normalize(service) == expected