from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB = (ROOT / "services/chimera-web/chimera_web.py").read_text(encoding="utf-8")
NETCTL = (ROOT / "tools/network/chimera-netctl.sh").read_text(encoding="utf-8")
DOCKER = (ROOT / "Dockerfile").read_text(encoding="utf-8")
DESKTOP = (ROOT / "desktop/aurora/network-manager.desktop").read_text(encoding="utf-8")


def test_authenticated_network_api_has_explicit_allowlist_and_ip_validation():
    assert 'if path == "/api/network/configure":' in WEB
    assert 'mode not in {"auto", "dhcp4", "dhcp6", "static4", "static6"}' in WEB
    assert "ipaddress.ip_interface(address)" in WEB
    assert "ipaddress.ip_address(gateway)" in WEB
    assert "Path(\"/sys/class/net\", iface).exists()" in WEB
    assert "audit(\"network:\" + mode + \":\" + iface" in WEB
    assert "shell=True" not in WEB


def test_web_console_exposes_ipv4_and_ipv6_network_controls():
    assert 'id="netmode"' in WEB
    assert 'value="static4"' in WEB and 'value="static6"' in WEB
    assert "configureNetwork()" in WEB
    assert "loadNetwork()" in WEB


def test_network_helper_is_installed_for_web_console():
    assert "chimera-netctl.sh" in DOCKER
    assert "network-manager-gnome" in DOCKER
    assert "network-manager.desktop" in DOCKER
    assert "nm-connection-editor" in DESKTOP
    assert "Name[ar]=مدير الشبكة" in DESKTOP
    for mode in ("dhcp4", "dhcp6", "static4", "static6", "auto"):
        assert mode in NETCTL
    assert "GENERAL.CONNECTION" in NETCTL and "GENERAL.TYPE" in NETCTL
    assert "Wi-Fi has no active connection profile" in NETCTL
    dhcp4 = NETCTL.split("dhcp4(){", 1)[1].split("dhcp6(){", 1)[0]
    dhcp6 = NETCTL.split("dhcp6(){", 1)[1].split("static(){", 1)[0]
    static = NETCTL.split("static(){", 1)[1].split('case "${1:-help}"', 1)[0]
    assert "ipv4.method auto" in dhcp4 and "ipv6.method auto" not in dhcp4
    assert "ipv6.method auto" in dhcp6 and "ipv4.method disabled" not in dhcp6
    assert "ipv6.method auto" not in static and "ipv4.method auto" not in static
    assert 'ipv4.method auto ipv6.method auto' in NETCTL


if __name__ == "__main__":
    test_authenticated_network_api_has_explicit_allowlist_and_ip_validation()
    test_web_console_exposes_ipv4_and_ipv6_network_controls()
    test_network_helper_is_installed_for_web_console()
    print("PASS: authenticated IPv4/IPv6 network manager contracts")
