# Dataset attribution

Photographic source: Eduardo Farinati Leite, Pedro Sidra de Freitas, Alexandre Ribeiro Frasson, Ezequiel Eric Olejaz Freire, Cláudio Rosito Jung, João Francisco Valiati, and Alessandra Harrison. “A multimodal 3D dataset of an oil and gas non-operational replica.” *Scientific Data* (2026), [https://doi.org/10.1038/s41597-026-08663-5](https://doi.org/10.1038/s41597-026-08663-5). Dataset: [NORA, Zenodo record 15269127](https://doi.org/10.5281/zenodo.15269127), Creative Commons Attribution 4.0 International (CC BY 4.0).

This project uses selected panorama images from the dataset and creates perspective crops for SfM/MVS. Original full-resolution panoramas are fetched from the official Zenodo record by `download_nora_sample.py` and are excluded from Git. The derived perspective images are retained with the source scan and view direction in `view_manifest.json`.
