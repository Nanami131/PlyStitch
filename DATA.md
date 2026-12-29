# CT replay data

These level-0 CT subvolumes come from the [Vesuvius Challenge open data collection](https://scrollprize.org/data) by Scroll Prize and its contributors, under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). I cropped the arrays around ATLAS-15k surface patches and stored the ZYX voxel origins with the samples. No inferred surfaces are encoded in the CT. ATLAS-15k geometry is by Samir Lerognon (Qualzz20), MIT.

Each file is named for a paired case or a transferred outline. [Study sources](study/sources.csv) gives scan URLs, source IDs, crop offsets and CT box coordinates. Extract the archive into the PlyStitch project root and run `python replay.py --all`. See [REPRODUCE.md](REPRODUCE.md) for the sampling rule and terms.
