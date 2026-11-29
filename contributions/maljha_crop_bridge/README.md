# Cross-pipeline crop manifest adapter — Maljha

Adds a small optional converter under `contributions/` that turns the *actual CSV detection/crop columns specified by the maintainer* into the `detections.jsonl` keys used by a Stage 3 reader comparison module. Does **not** replace any MolCensus detection code and does not pretend to be a tested interface to all MolCensus output formats.

```
cd contributions/maljha_crop_bridge
python -m unittest discover -v -p 'test_*.py'
python bridge.py --input /path/to/crops.csv --output /path/to/regions_for_reader.jsonl \
  --paper-col paper_id --page-col page --region-col region_id --crop-col crop_path
```

If MolCensus uses different headers, pass their names explicitly. File paths are preserved as provided; this utility does **not** execute MolDetV2 or pretrained recognition models.

The conversion preserves paper/page/region identifiers. To integrate truly with MolCensus, the maintainer must confirm its crop export schema and path conventions. No course-private files included.
