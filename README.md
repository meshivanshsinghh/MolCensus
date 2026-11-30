# MolCensus

[![tests](https://github.com/meshivanshsinghh/MolCensus/actions/workflows/tests.yml/badge.svg)](https://github.com/meshivanshsinghh/MolCensus/actions/workflows/tests.yml)
![python](https://img.shields.io/badge/python-3.10-475569)
[![license](https://img.shields.io/badge/license-MIT-1baf7a)](LICENSE)

MolCensus benchmarks optical chemical structure recognition (OCSR) on whole research papers rather than on
pre-cropped images. It renders every page of a PDF, detects the molecule drawings, converts each drawing to a SMILES
string with one or more recognition tools, and compares the output with a list of every molecule the paper reports.
For each molecule the tools miss, it then works out why.

The full write-up, with figures, confidence intervals and references, is at
<https://meshivanshsinghh.github.io/MolCensus/>. How each number is computed is described in
[docs/methods.md](docs/methods.md).

<p align="center"><img src="docs/images/pipeline.svg" alt="The two pipelines: crop readers, and BioMiner" width="760"></p>

## Results

The main test set is six medicinal chemistry papers from AAI 6630 at Northeastern University (fall 2026). Their
answer key lists 220 distinct molecules (219 distinct InChIKeys). The papers and the key are private, so the
repository reports totals per paper only.

Three crop readers, MolScribe, MolSight and MolGlyph, read the same 237 drawings found by the MolDetV2 detector.
Matched by InChIKey, they found 73 of the 219 molecules between them. Of the 146 they missed, 138 never appear as a
complete drawing: they exist only as rows of R-group tables under a shared core. Two are drawn in full but were
misread, and six could not be assigned a cause. A tool that reads one drawing at a time can therefore reach at most
34% to 37% recall on these papers, and the three readers together are already at 33%.

<p align="center"><img src="docs/images/where_molecules_are_lost.svg" alt="Course molecules per paper, by what happened to them" width="760"></p>

BioMiner (Yan et al., 2026) reads the whole PDF and fills in R-group tables with a language model. We ran it with
Gemini 3.5 Flash on Google Cloud Vertex AI in place of its own BioMiner-Instruct model. Counting every whole structure
it reads, it reached 34.1% recall at 78.9% precision, and it found 12 molecules that no crop reader found, all of them
from R-group tables.

| Tool or rule | Recall | Precision | F1 |
|---|---:|---:|---:|
| MolScribe | 22.7% | 29.6% | 0.257 |
| MolSight | 24.1% | 30.8% | 0.270 |
| MolGlyph | 27.7% | 37.4% | 0.319 |
| BioMiner, linked structures only | 21.4% | 81.0% | 0.338 |
| BioMiner, every whole structure | 34.1% | 78.9% | 0.476 |
| BioMiner, including table fragments | 35.0% | 44.5% | 0.392 |

The table pools the six papers under the canonical SMILES rule (220 molecules). The report gives a 95% interval for
each rate. The hollow marker in the figure is a teammate's run with BioMiner-Instruct, the authors' fine-tuned model,
which counts linked structures only. Under that same linked rule it reached 34.5% recall at 72.4% precision, against
our 21.4% and 81.0% with Gemini, so the difference is the linking model.

<p align="center"><img src="docs/images/precision_recall.svg" alt="Precision against recall for each tool on the course papers" width="760"></p>

On 12 BioVista papers, most of BioMiner's shortfall lies in linking structures to compound labels, not in reading
them. For fully drawn structures, counting what its reader found but the language model did not link raises mean
recall from 36.1% to 59.4%; the published figure is 65.4%.

Public benchmarks rank the readers in a different order from the course papers. On USPTO patent images MolScribe is
the most accurate of the three (93.3%) and MolGlyph the least (74.1%), while on the course papers MolGlyph finds the
most molecules. The matching rule matters as well. MolScribe scores 95.9% on UOB by InChIKey and 87.3% by canonical
SMILES, and most of the difference is tautomers. Under canonical SMILES, our UOB numbers equal a teammate's run on the
same images.

When all three readers agree on a drawing, the reading is correct more often than MolScribe's most confident readings
(71.4% against 59.6% precision, 59 drawings each). With six papers, though, the 95% paper-bootstrap interval for the
difference still includes zero.

Four faults during the project ran to completion without an error message. MolScribe on macOS returned nothing for
any drawing with an abbreviation such as Me or Ph. The GPU machine image mixed two cuDNN versions, so two readers
scored zero on every public set. MinerU crashed but exited with status 0. A Gemini key was held to free-tier quota,
and BioMiner carried on with empty answers. Known-answer checks caught each fault, and the setup and run scripts now
include those checks.

## Repository layout

| Path | Contents |
|---|---|
| `run_pipeline.py` | Runs the pipeline steps in order: prepare, render, detect, recognize, score, public, report |
| `configs/` | Settings: `default.yaml` for a laptop, `aws*.yaml` for the GPU runs |
| `src/molcensus/` | Page rendering, MolDetV2 detection, one wrapper per reader, scoring with intervals, reports |
| `scripts/aws/` | Setup and run scripts for one AWS GPU instance, with a step-by-step guide |
| `scripts/analysis/` | The analyses behind the write-ups: BioMiner run facts and scores, the recall ceiling, follow-up tests |
| `scripts/report/` | `collect.py` gathers the report's numbers; `build_site.py` builds the report page and the figures above |
| `docs/` | The report page, [methods](docs/methods.md), [usage](docs/usage.md) and a write-up of each GPU run |
| `results/` | Metrics and figures from the laptop run; no SMILES for the private papers |
| `tests/` | Unit tests, run on every push |

## Installation

Python 3.10 is required, because MolScribe pins older libraries.

```bash
git clone https://github.com/meshivanshsinghh/MolCensus.git
cd MolCensus
uv venv --python 3.10 && source .venv/bin/activate
uv pip install -r requirements.txt
pytest -q
```

## Running

The public-set benchmark needs no private data. It downloads MolScribe's evaluation images once (184 MB) and the
MolScribe weights (1.1 GB), then scores MolScribe on fixed samples of 300 USPTO and 300 ACS images against the
published accuracy:

```bash
python run_pipeline.py --steps public,report
```

The scores are written to `results/public/public_metrics.csv` and `results/RESULTS.md`. With the course papers and
their answer key in `data/` (see [data/README.md](data/README.md)), `python run_pipeline.py` runs every step. The
report page and its figures are rebuilt from the committed data file with `python scripts/report/build_site.py`.
Settings, outputs and how to add a reader are covered in [docs/usage.md](docs/usage.md).

## Data

The six course papers and their answer key are not in this repository or its history. The papers are copyrighted
journal articles, and the answer key is private sponsor data shared through AAI 6630. No file in the repository holds
a SMILES string, a drawing or a compound name from them.

Public data is downloaded on first use and never committed:

| Data | Source | Terms |
|---|---|---|
| USPTO, UOB, CLEF, ACS and Staker images | MolScribe's evaluation archive `real.zip`, Hugging Face repository `yujieq/MolScribe` | MIT license on the repository; the images come from their original publishers |
| BioVista: 8,861 labelled crops and per-paper structure labels | The Google Drive links in [BioMiner's README](https://github.com/jiaxianyan/BioMiner) (Yan et al., 2026) | As set by the BioVista authors; downloaded by hand into `data/biovista/` |

Model weights are downloaded into `models/`: MolScribe (`yujieq/MolScribe`), MolSight-base (`Robert-zwr/MolSight`),
MolGlyph (`jiaxianustc/MolGlyph`, gated, so accept its terms on Hugging Face first) and MolDetV2
(`UniParser/MolDetv2`, for non-commercial use only). Each keeps its own license.

## GPU runs

MolSight, MolGlyph and BioMiner need a GPU with 24 GB of memory. [scripts/aws/README.md](scripts/aws/README.md) sets
up one AWS instance step by step: `setup.sh` installs every tool and checks each one on known inputs, and
`run_all.sh` runs the stages, uploads the results to S3 and stops the instance. BioMiner also needs a Google Cloud
project with Vertex AI. The guide connects the instance to it through workload identity federation, so no key is
stored on the instance, and it uses placeholders for every account-specific value. Both GPU runs together cost about
$25 at list price.

## Acknowledgements

MolCensus was written by Shivansh Singh for AAI 6630, Applied Computer Vision, at Northeastern University (fall
2026). Teammates Muhammad Obaidullah and Maljha Fatima Syeda ran the group's multi-reader, whole-PDF and BioVista
benchmarks; the report compares our numbers with theirs and credits them where they appear.

The work builds on [MolScribe](https://github.com/thomas0809/MolScribe) (Qian et al., 2023),
[MolSight](https://github.com/hustvl/MolSight), [MolGlyph and BioMiner](https://github.com/jiaxianyan/BioMiner)
(Yan et al., 2026), [MolDetV2](https://huggingface.co/UniParser/MolDetv2), [RDKit](https://www.rdkit.org), MinerU and
PyMuPDF. Scoring follows the paper-level precision and recall of Gulluoglu et al. (2026).

## References

- Gulluoglu, H. S. A., et al. (2026). Practical use of advanced AI frameworks on real-life scientific problems: Three
  case studies. *bioRxiv*. https://doi.org/10.64898/2026.06.23.734132
- Heller, S. R., McNaught, A., Pletnev, I., Stein, S., and Tchekhovskoi, D. (2015). InChI, the IUPAC International
  Chemical Identifier. *Journal of Cheminformatics, 7*, 23. https://doi.org/10.1186/s13321-015-0068-4
- Qian, Y., Guo, J., Tu, Z., Li, Z., Coley, C. W., and Barzilay, R. (2023). MolScribe: Robust molecular structure
  recognition with image-to-graph generation. *Journal of Chemical Information and Modeling, 63*(7), 1925-1934.
  https://doi.org/10.1021/acs.jcim.2c01480
- Yan, J., et al. (2026). BioMiner: A multi-modal system for automated mining of protein-ligand bioactivity data from
  literature. *arXiv*. https://arxiv.org/abs/2604.21508

## Citation

```bibtex
@software{singh2026molcensus,
  author = {Singh, Shivansh},
  title  = {MolCensus: chemical structure recognition benchmarked on whole research papers},
  year   = {2026},
  url    = {https://github.com/meshivanshsinghh/MolCensus}
}
```

## License

MIT, see [LICENSE](LICENSE). The models and data sets keep their own licenses.
