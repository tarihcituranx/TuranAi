"""Linux paket yöneticisi komutları (resmî paket adlarıyla)."""
from core import bootstrap


def which_only(name):
    return lambda manager: f"/usr/bin/{manager}" if manager == name else None


def test_linux_install_commands():
    assert bootstrap.linux_install_command(["git", "python", "node"], which_only("apt-get")) == \
        ["apt-get", "install", "-y", "git", "python3", "python3-venv", "python3-pip", "nodejs", "npm"]
    assert bootstrap.linux_install_command(["node"], which_only("dnf")) == ["dnf", "install", "-y", "nodejs"]
    assert bootstrap.linux_install_command(["python"], which_only("pacman")) == \
        ["pacman", "-S", "--needed", "--noconfirm", "python", "python-pip"]
    assert bootstrap.linux_install_command(["git"], which_only("zypper")) is None
    assert bootstrap.linux_install_command([], which_only("apt-get")) is None
