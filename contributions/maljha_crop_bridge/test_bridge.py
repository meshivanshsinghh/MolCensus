import csv, tempfile, unittest, json
from pathlib import Path
from bridge import convert

class TestBridge(unittest.TestCase):
  def test_two_regions(self):
    with tempfile.TemporaryDirectory() as t:
      inp=Path(t)/'detections.csv';out=Path(t)/'converted.jsonl'
      with inp.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['paper_id','page','region_id','crop_path']);w.writeheader()
        w.writerows([{'paper_id':'19','page':'8','region_id':'r1','crop_path':'a.png'},
                     {'paper_id':'19','page':'8','region_id':'r2','crop_path':'b.png'}])
      assert convert(inp,out)==2
      rows=[json.loads(x) for x in out.read_text().splitlines()]
      assert rows[0]['page_id']=='8' and rows[1]['region_id']=='r2'
  def test_duplicates_rejected(self):
    with tempfile.TemporaryDirectory() as t:
      inp=Path(t)/'in.csv';out=Path(t)/'out.jsonl'
      inp.write_text('paper_id,page,region_id,crop_path\n19,8,r1,a.png\n19,8,r1,a.png\n')
      with self.assertRaisesRegex(ValueError,'Duplicate'):
        convert(inp,out)
