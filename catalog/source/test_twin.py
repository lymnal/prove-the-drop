"""No API token or network required. Synthetic exports do not establish platform compatibility."""
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4, UUID
from zipfile import ZipFile
from xml.etree import ElementTree as ET

import connect
import run_twin as rt

class TwinTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)
        self.env,self.arm=str(uuid4()),str(uuid4())
        self.cw=Mock()
        self.cw.environments.list.return_value=[]
        self.cw.environments.create.return_value.uuid=self.env
        self.cw.get_scene.return_value.add_twin.return_value.uuid=self.arm

    def test_existing_untouched(self):
        self.cw.environments.list.return_value=[SimpleNamespace(name=connect.NAME)]
        with self.assertRaises(ValueError):
            connect.setup(self.cw,str(uuid4()),self.path)
        self.cw.environments.create.assert_not_called()
        self.cw.environments.delete.assert_not_called()
        self.cw.get_scene.assert_not_called()

    def test_new_environment(self):
        self.assertEqual(connect.setup(self.cw,str(uuid4()),self.path),(self.env,self.arm))
        self.cw.get_scene.assert_called_once_with(self.env)
        self.cw.get_scene.return_value.add_twin.assert_called_once_with(
            asset_key=connect.ARM,name="so101_robot",position=[0,0,0],fixed_base=True)
        self.cw.affect.assert_not_called()

    def fixture(self, bad_path=False):
        # Fixture simulates the UUID-prefixed naming convention of a flat export.
        model=rt.ROOT/"model"
        tree=ET.parse(model/"so101.xml")
        pref=UUID(self.arm).hex+"__"
        for elem in tree.iter():
            for key in ("name","joint","body","body1","body2"):
                if elem.get(key) in rt.NAMES:
                    elem.set(key,pref+elem.get(key))
        def export(env,path):
            self.assertEqual(env,self.env)
            with ZipFile(path,"w") as z:
                z.writestr("mujoco_scene.xml",ET.tostring(tree.getroot()))
                if bad_path:
                    z.writestr("../escape","x")
                for asset in (model/"assets").rglob("*"):
                    if asset.is_file():
                        z.write(asset,asset.relative_to(model).as_posix())
        self.cw.environments.export_mujoco_scene.side_effect=export
        connect.download(self.cw,self.env,self.arm,self.path)

    def test_changed_archive(self):
        self.fixture()
        with (self.path/"scene.zip").open("ab") as f:
            f.write(b"x")
        with self.assertRaisesRegex(ValueError,"changed"):
            rt.unpack(self.path,self.path/"extracted")

    def test_path_escape(self):
        self.fixture(True)
        with self.assertRaisesRegex(ValueError,"path"):
            rt.unpack(self.path,self.path/"extracted")
        self.assertFalse((self.path/"escape").exists())

    def test_wrong_twin(self):
        self.fixture()
        rt.unpack(self.path,self.path/"extracted")
        with self.assertRaisesRegex(ValueError,"six joints"):
            rt.compose(self.path/"extracted"/"mujoco_scene.xml",uuid4().hex+"__")

    def test_local_arm_and_recovery(self):
        self.fixture()
        rt.run(self.path,self.path/"output")

if __name__=="__main__":
    unittest.main()
