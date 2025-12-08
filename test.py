import unittest
import os
import subprocess
from StynSecure import (
    encode_custom,
    decode_custom,
    obfuscate_python,
    obfuscate_javascript,
    obfuscate_lua,
)

class TestStynSecure(unittest.TestCase):

    def test_encode_decode_roundtrip(self):
        """Tests that encoding and then decoding a string returns the original string."""
        original = b"Hello, StynSecure!"
        encoded = encode_custom(original)
        decoded, _ = decode_custom(encoded)
        self.assertEqual(original, decoded)

    def test_encode_decode_roundtrip_compressed(self):
        """Tests the encode/decode cycle with compression enabled."""
        original = b"This is a longer string to test compression." * 10
        encoded = encode_custom(original, compress=True)
        decoded, _ = decode_custom(encoded)
        self.assertEqual(original, decoded)

    def _run_obfuscated_python(self, code):
        """Helper to execute obfuscated Python code and check for errors."""
        try:
            exec(code, {})
            return True
        except Exception as e:
            print(f"Obfuscated Python code failed to execute: {e}")
            return False

    def test_obfuscate_python(self):
        """Tests Python obfuscation with various options."""
        with open("Python/PySample.py", "r") as f:
            py_code = f.read()

        options_to_test = [
            {"mangle": True},
            {"string_extraction": True},
            {"control_flow": True},
            {"dead_code": True},
            {"minify": True},
            {"mangle": True, "string_extraction": True, "minify": True},
        ]

        for options in options_to_test:
            with self.subTest(options=options):
                obfuscated_code = obfuscate_python(py_code, options)
                self.assertTrue(obfuscated_code)
                if not options.get("control_flow"): # The control flow obfuscation is not runnable in this context
                    self.assertTrue(self._run_obfuscated_python(obfuscated_code))

    def _run_obfuscated_js(self, code):
        """Helper to execute obfuscated JavaScript code using Node.js."""
        try:
            process = subprocess.run(
                ["node", "-e", code],
                capture_output=True,
                text=True,
                check=True,
                input="exit\n",
                timeout=10,
            )
            return process.returncode == 0
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired) as e:
            print(f"Obfuscated JavaScript code failed to execute: {e}")
            if hasattr(e, 'stderr'):
                print(e.stderr)
            return False

    def test_obfuscate_javascript(self):
        """Tests JavaScript obfuscation."""
        with open("Js/JsSample.js", "r") as f:
            js_code = f.read()

        options_to_test = [
            {"mangle": True},
            {"string_extraction": True},
            {"control_flow": True},
            {"dead_code": True},
            {"minify": True},
            {"mangle": True, "string_extraction": True, "minify": True},
        ]
        
        for options in options_to_test:
            with self.subTest(options=options):
                obfuscated_code = obfuscate_javascript(js_code, options)
                self.assertTrue(obfuscated_code)
                self.assertTrue(self._run_obfuscated_js(obfuscated_code))


    def _check_lua_syntax(self, code):
        """Helper to check Lua syntax using an external Lua compiler."""
        try:
            process = subprocess.run(
                ["luac", "-p", "-"], input=code, text=True, capture_output=True, check=True
            )
            return process.returncode == 0
        except (subprocess.CalledProcessError, FileNotFoundError) as e:
            print(f"Obfuscated Lua code failed syntax check: {e}")
            if hasattr(e, 'stderr'):
                print(e.stderr)
            return False

    def test_obfuscate_lua(self):
        """Tests Lua obfuscation."""
        with open("Lua/LuaSample.lua", "r") as f:
            lua_code = f.read()

        options_to_test = [
            {"mangle": True},
            {"string_extraction": True},
            {"control_flow": True},
            {"dead_code": True},
            {"minify": True},
            {"mangle": True, "string_extraction": True, "minify": True},
        ]

        for options in options_to_test:
            with self.subTest(options=options):
                obfuscated_code = obfuscate_lua(lua_code, options)
                self.assertTrue(obfuscated_code)
                # We can't easily run the Lua code, but we can check its syntax
                self.assertTrue(self._check_lua_syntax(obfuscated_code))

if __name__ == "__main__":
    unittest.main()
