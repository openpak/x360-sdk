"""Host checks for fixed-address title and DLL packaging, no console claims."""
import importlib.util
from pathlib import Path
import struct
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location("elf2xex", Path(__file__).parents[1] / "tools/elf2xex.py")
packer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(packer)


class PackagingTests(unittest.TestCase):
    def pack(self, base, dll, omit_system_flags=False):
        sections = [dict(name=".text", flags=6, address=base + 0x10000, size=4,
                         data=bytes.fromhex("4e800020"))]
        image, runs = packer.build_image(sections, base, 0x1000 if dll else packer.PAGE_BYTES)
        packer.pe_headers(image, runs, base + 0x10000, 65536, base, dll)
        args = SimpleNamespace(image_base=base, dll=dll, stack_size=65536, title_id=0x5853444B,
                               omit_dll_system_flags=omit_system_flags)
        return packer.build_xex(image, runs, base + 0x10000, {}, args)

    def test_system_flags_control_changes_only_optional_header(self):
        baseline = self.pack(0x92000000, True)
        candidate = self.pack(0x92000000, True, True)
        def headers(data):
            count = struct.unpack_from(">I", data, 20)[0]
            return dict(struct.unpack_from(">II", data, 24 + 8 * i) for i in range(count))
        before, after = headers(baseline), headers(candidate)
        self.assertEqual(before.keys() - after.keys(), {packer.HEADER_SYSTEM_FLAGS})
        self.assertEqual(after.keys() - before.keys(), set())
        self.assertEqual(before[packer.HEADER_SYSTEM_FLAGS], 1)
        # Header offsets/digests change, but loaded PE code/data must not.
        a = struct.unpack_from(">I", baseline, 8)[0]
        b = struct.unpack_from(">I", candidate, 8)[0]
        self.assertEqual(baseline[a:], candidate[b:])

    def test_system_flags_control_rejects_title(self):
        with self.assertRaises(SystemExit):
            self.pack(0x82000000, False, True)

    def test_title_and_dll_headers_agree(self):
        for base, dll in [(0x82000000, False), (0x91000000, True)]:
            with self.subTest(dll=dll):
                data = self.pack(base, dll)
                magic, flags, payload, _, security, count = struct.unpack_from(">4sIIIII", data)
                self.assertEqual(magic, b"XEX2")
                self.assertEqual(flags, 10 if dll else 1)
                self.assertEqual(struct.unpack_from(">I", data, security + 0x10C)[0], 0x10000000 if dll else 0)
                self.assertEqual(struct.unpack_from(">I", data, security + 0x180)[0],
                                 (len(data) - payload) // (0x1000 if dll else packer.PAGE_BYTES))
                table = dict(struct.unpack_from(">II", data, 24 + 8 * i) for i in range(count))
                self.assertEqual(table[packer.HEADER_IMAGE_BASE_ADDRESS], base)
                self.assertEqual(table[packer.HEADER_ENTRY_POINT], base + 0x10000)
                self.assertEqual(packer.HEADER_TLS_INFO in table, not dll)
                self.assertEqual(packer.HEADER_EXECUTION_INFO in table, not dll)
                self.assertEqual(struct.unpack_from(">I", data, security + 0x110)[0], base)
                pe = payload + struct.unpack_from("<I", data, payload + 0x3C)[0]
                self.assertEqual(data[pe:pe + 4], b"PE\0\0")
                characteristics = struct.unpack_from("<H", data, pe + 22)[0]
                self.assertEqual(bool(characteristics & 0x2000), dll)
                self.assertEqual(struct.unpack_from("<I", data, pe + 24 + 28)[0], base)
                self.assertEqual(struct.unpack_from("<I", data, pe + 24 + 16)[0], 0x10000)

    def test_mismatched_base_rejected(self):
        with self.assertRaises(SystemExit):
            packer.build_image([dict(name=".text", flags=6, address=0x82010000,
                                    size=4, data=b"1234")], 0x91000000)

    def test_import_records_use_module_base(self):
        base = 0x91000000
        image = bytearray(32)
        libraries = {"xam.xex": [dict(slot=base, thunk=base + 8, ordinal=0x1CF)]}
        packer.patch_import_records(image, libraries, base)
        self.assertEqual(struct.unpack_from(">I", image, 0)[0], 0x1CF)
        self.assertEqual(struct.unpack_from(">II", image, 8), (0x010001CF, 0x020001CF))


if __name__ == "__main__":
    unittest.main()
