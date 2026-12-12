# 52-second showcase

Extract this folder next to the 44-second Virality-Labs.mp4 master. The master can also be rebuilt from the main source archive. Run the following command from the folder containing both the master and extras directory, with FFmpeg on PATH. Use a fresh output name.

~~~sh
bash extras/render.sh ../Virality-Labs.mp4 ../Showcase.mp4
~~~

The script resolves both arguments relative to extras. At 33.5 seconds it inserts eight seconds from actual Chrome captures of the editing timeline, approval screen, Devin result and paired audience check. The music repeats eight seconds of our original score. No network access or provider jobs are required.
