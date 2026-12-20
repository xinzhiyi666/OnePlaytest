import tempfile
import unittest
from pathlib import Path

from asset_gate import audit


POINTER = "version https://git-lfs.github.com/spec/v1\noid sha256:" + "a" * 64 + "\nsize 9000\n"


class AssetGateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.assets = self.root / "Assets"
        self.assets.mkdir()

    def asset(self, name, digit, content=""):
        path = self.assets / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(content.encode())
        path.with_name(path.name + ".meta").write_bytes(f"guid: {digit * 32}\n".encode())
        return path

    def test_move_preserves_identity(self):
        self.asset("Old.mat", "a")
        self.asset("Main.unity", "b", "m_Material: {fileID: 1, guid: " + "a"*32 + "}")
        self.assertEqual(audit(self.root)["assets"]["a"*32], "Assets/Old.mat")
        for ext in ("", ".meta"):
            (self.assets / ("Old.mat" + ext)).rename(self.assets / ("New.mat" + ext))
        result = audit(self.root)
        self.assertEqual(result["assets"]["a"*32], "Assets/New.mat")
        self.assertFalse(result["failures"] or result["warnings"])

    def test_metadata_faults(self):
        self.asset("A.mat", "a")
        self.asset("B.mat", "A")
        self.asset("Deleted.mat", "b").unlink()
        (self.assets / "Missing.cs").touch()
        self.asset("Bad.mat", "x")
        errors = "\n".join(audit(self.root)["failures"])
        for message in ("Duplicate GUID", "Deleted.mat", "Missing.cs", "Invalid GUID"):
            self.assertIn(message, errors)

    def test_editor_paths(self):
        self.asset("A.mat", "a")
        self.asset("Editor/Build.cs", "b", r'''
            // "Assets/Comment.mat"
            Load("Assets/A.mat");
            Load("Packages/package/Item.mat");
            Load("Assets/a.mat");
            Load(@"Assets\A.mat");
            Load("Assets/Lost.mat");
        ''')
        errors = audit(self.root)["failures"]
        self.assertEqual(len(errors), 3, errors)
        self.assertIn("forward slashes", "\n".join(errors))

    def test_external_and_builtin(self):
        self.asset("ThirdParty/Example.prefab", "a", "guid: " + "b"*32)
        self.asset("Main.prefab", "c", "guid: 0000000000000000e000000000000000\nguid: " + "d"*32)
        result = audit(self.root)
        self.assertFalse(result["failures"])
        self.assertEqual(len(result["warnings"]), 1)
        self.assertIn("d"*32, result["warnings"][0])

    def test_lfs(self):
        self.asset("Main.mat", "a", "m_Texture: {guid: " + "b"*32 + "}")
        self.asset("ThirdParty/Used.png", "b", POINTER)
        self.asset("ThirdParty/Demo.png", "c", POINTER)
        self.asset("Player.fbx", "d", POINTER)
        errors = audit(self.root)["failures"]
        self.assertEqual(len(errors), 2, errors)
        self.assertIn("Used.png", "\n".join(errors))
        self.assertIn("Player.fbx", "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
