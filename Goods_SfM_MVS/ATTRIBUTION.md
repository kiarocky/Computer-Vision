# Data attribution

## Synthetic photogrammetry views and Adidas shoe asset

Dataset: Marco Callieri, Daniela Giorgi, Massimiliano Corsini, and Marco Sorrenti, *Synthetic Photogrammetric Survey Dataset*, Zenodo, DOI [10.5281/zenodo.15402118](https://doi.org/10.5281/zenodo.15402118), CC BY 4.0. The distributed sample here is modified: it contains only the 48 diffuse-only Adidas views, downscaled to 1280 × 1280, composited onto a neutral background, and accompanied by binary masks derived from the source alpha channel.

Original shoe model: **“Scanned Adidas Sports Shoe” by 3Digify**, [Sketchfab model](https://skfb.ly/QZo9), CC BY 4.0. The model files in `reference/` are included as comparison geometry and for shape evaluation; they are not used to create the COLMAP reconstruction.

## Amazon product gallery

Product: **Klepe Men's Running Shoes**, ASIN `B086T3Z27G`, Amazon India. The eight product images in `amazon_catalog_sample/images/` are taken from the Amazon Berkeley Objects (ABO) dataset, which is licensed CC BY 4.0 and requests attribution to **Amazon.com** and to the ABO dataset creators: Matthieu Guillaumin, Thomas Dideriksen, Kenan Deng, Himanshu Arora, Arnab Dhua, Xi (Brian) Zhang, Tomas Yago-Vicente, Jasmine Collins, Shubham Goel, and Jitendra Malik. See the [ABO dataset page](https://amazon-berkeley-objects.s3.amazonaws.com/index.html) and its [CVPR 2022 paper](https://doi.org/10.1109/CVPR52688.2022.00078).

License: [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Changes: selected images extracted from the dataset and renamed for this project; original image pixels were not edited.
