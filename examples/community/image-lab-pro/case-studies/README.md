# Image Lab Pro: case studies

Case studies from real Image Lab Pro runs. Each folder is a self-contained static page: relative asset paths, no build step to view it.

```
case-studies/<slug>/
  index.html             the page (styles, gallery, full-size view and direction switcher inline)
  case-study-data.json   the data model: one object per direction, with every image, its settings and its check results
  assets/d<N>-alternative-<NN>.jpg   the generated images, JPEG q95, at most 2048 px on the long side (progressive)
```

A case study is not produced on every run: it is one run worth showing, built with
`python scripts/image.py case-study --dir <experiment> --out case-studies/<slug> --meta <meta.json>`
(see [`references/case-study/README.md`](../references/case-study/README.md)). The files each page was built from sit beside its folder:
the meta file (`<slug>.meta.json`), the brief word for word (`.prompt.txt`), the recorded check results (`.verdicts.json`) and,
when the run used a Trend Scan, its Trend Sheet (`.trends.json`). The plan, the ledger and any reference photo are not included.

## Index

| Slug | Brief | Run | Hosted |
|---|---|---|---|
| [`embroidery-creative-directions`](./embroidery-creative-directions/) | A 3:4 poster that keeps the top half of a travel photograph and reimagines the bottom half as fiber embroidery | Creative Direction, 4 directions (two trend-inspired), 32 images on GPT Image 2.5 Sunburst, $0.8373 | [page](https://maxaibuilds.github.io/embroidery-creative-directions/) |

The embroidery case study shows a real person. It was published only after the right to publish it was confirmed
(`acknowledge-person --publish`).
