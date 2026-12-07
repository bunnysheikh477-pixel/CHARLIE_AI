import dis
import sys


def _patch_python_310_disassembler():
    if sys.version_info[:3] != (3, 10, 0):
        return

    original_get_const_info = dis._get_const_info

    def get_const_info(argument, constants):
        try:
            return original_get_const_info(argument, constants)
        except IndexError:
            return None, "invalid constant index"

    dis._get_const_info = get_const_info


if __name__ == "__main__":
    _patch_python_310_disassembler()
    sys.argv = ["PyInstaller", "--noconfirm", "--clean", "Charlie.spec"]

    from PyInstaller.__main__ import run

    run()
