import pathlib, unittest, re
class Catalog(unittest.TestCase):
    def test_structure(self):
        root=pathlib.Path(__file__).resolve().parents[1]
        files=list(root.glob('*/SKILL.md'))
        self.assertEqual(len(files),5)
        for p in files:
            s=p.read_text(encoding='utf-8')
            self.assertTrue(s.startswith('---\nname: '+p.parent.name+'\ndescription: '))
            for section in ('Scopo','Input','Procedura','Output','Guardrail'):
                self.assertIn('## '+section,s)
            for link in re.findall(r'\]\((\.\./[^)]+)\)',s): self.assertTrue((p.parent/link).is_file())
