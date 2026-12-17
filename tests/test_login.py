"""fhk login, against fake browser profiles (never the real ones)."""
import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kit import login  # noqa: E402

TOKEN = "p0-FAKE.TOKEN.for.tests.only"


def encrypt(plain, password, iterations, prefix=b""):
    key = hashlib.pbkdf2_hmac("sha1", password, b"saltysalt", iterations, 16)
    r = subprocess.run(["openssl", "enc", "-aes-128-cbc", "-K", key.hex(), "-iv", "20" * 16],
                       input=prefix + plain.encode(), capture_output=True, check=True)
    return b"v10" + r.stdout


def chrome_db(path, encrypted, meta_version):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE meta (key TEXT, value TEXT)")
    con.execute("INSERT INTO meta VALUES ('version', ?)", (str(meta_version),))
    con.execute("CREATE TABLE cookies (host_key TEXT, name TEXT, value TEXT, encrypted_value BLOB, "
                "last_access_utc INTEGER)")
    con.execute("INSERT INTO cookies VALUES ('.familysearch.org', 'fssessionid', '', ?, 5)", (encrypted,))
    con.execute("INSERT INTO cookies VALUES ('.example.com', 'fssessionid', 'p0-not-this-one', x'', 9)")
    con.commit()
    con.close()


class Decrypt(unittest.TestCase):
    def test_old_format(self):
        enc = encrypt(TOKEN, b"secret", 1003)
        self.assertEqual(login.chromium_decrypt(enc, b"secret", 1003, 20), TOKEN)

    def test_new_format_strips_domain_hash(self):
        enc = encrypt(TOKEN, b"secret", 1003, prefix=hashlib.sha256(b".familysearch.org").digest())
        self.assertEqual(login.chromium_decrypt(enc, b"secret", 1003, 24), TOKEN)

    def test_wrong_password(self):
        enc = encrypt(TOKEN, b"secret", 1003)
        self.assertNotEqual(login.chromium_decrypt(enc, b"wrong", 1003, 20), TOKEN)


class Candidates(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.patches = [mock.patch.object(login, "HOME", self.home),
                        mock.patch.object(login, "MAC", True),
                        mock.patch.object(login, "_keychain_password", return_value=b"secret")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_finds_chrome_session_only_for_familysearch(self):
        db = os.path.join(self.home, "Library/Application Support/Google/Chrome/Default/Cookies")
        chrome_db(db, encrypt(TOKEN, b"secret", 1003), 20)
        found = list(login.chromium_candidates())
        self.assertEqual([t for _, t in found], [TOKEN])
        self.assertIn("Chrome (Default)", found[0][0])

    def test_firefox(self):
        prof = os.path.join(self.home, "Library/Application Support/Firefox/Profiles/abc.default")
        os.makedirs(prof)
        con = sqlite3.connect(os.path.join(prof, "cookies.sqlite"))
        con.execute("CREATE TABLE moz_cookies (name TEXT, value TEXT, host TEXT, lastAccessed INTEGER)")
        con.execute("INSERT INTO moz_cookies VALUES ('fssessionid', ?, '.familysearch.org', 1)", (TOKEN,))
        con.commit()
        con.close()
        self.assertEqual([t for _, t in login.firefox_candidates()], [TOKEN])

    def test_no_browsers(self):
        self.assertEqual(list(login.chromium_candidates()) + list(login.firefox_candidates()), [])


class Clean(unittest.TestCase):
    def test_forms(self):
        for raw in (TOKEN, f"Bearer {TOKEN}", f"Authorization: Bearer {TOKEN}\n", f'"{TOKEN}"', f" {TOKEN} "):
            self.assertEqual(login.clean(raw), TOKEN, raw)
        self.assertTrue(login.looks_like_token(TOKEN))
        self.assertFalse(login.looks_like_token("hello"))


if __name__ == "__main__":
    unittest.main()
