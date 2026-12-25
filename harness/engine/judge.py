"""No server, credentials or network required. Generate a report with the same arm from a trusted Cyberwave export."""
import argparse, json, hashlib, os, re, tempfile, datetime, base64, io, zipfile, webbrowser
from pathlib import Path
from xml.etree import ElementTree as ET
from uuid import UUID
HERE=Path(__file__).resolve().parent
def detect(archive):
    with zipfile.ZipFile(archive) as z:
        files=z.infolist()
        if len(files)>4096 or sum(f.file_size for f in files)>512*1024**2:raise ValueError('Scene too large')
        if len({x.filename for x in files})!=len(files):raise ValueError('Duplicate asset')
        if 'mujoco_scene.xml' not in z.namelist():raise ValueError('Expected an arm-only scene with mujoco_scene.xml at the ZIP root')
        if z.getinfo('mujoco_scene.xml').file_size>8*1024**2:raise ValueError('Unexpected model size')
        xml=z.read('mujoco_scene.xml')
        if b'<!DOCTYPE' in xml or b'<!ENTITY' in xml:raise ValueError('Unsupported XML declarations')
        root=ET.fromstring(xml)
        if root.find('.//extension') is not None or root.find('.//plugin') is not None:raise ValueError('No plugins supported')
        ids=set()
        for j in root.findall('.//worldbody//joint'):
            m=re.fullmatch(r'([0-9a-f]{32})__shoulder_pan',j.get('name',''))
            if m:ids.add(str(UUID(m[1])))
        if len(ids)!=1:raise ValueError('Expected exactly one exported SO-101 with a UUID joint prefix')
        return ids.pop()
