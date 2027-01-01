# Checking the song maker by hand

Automated: `python studio/run_tests.py songmaker band assistant backing`, then the whole suite and `npm run check` in
`studio/ui`.

1. **Off**: the Assistant screen has **Patches**, **Song** and **Loop**; **Song** and **Loop** show what they do and the
   switch, nothing is downloaded, and the service lists three tools.
2. **Install**: turn it on there, read what it takes, install, cancel half way, install again. Remove it: the songs stay.
3. **Ask**: "a slow blues in A at 70 bpm" with a local model and with an online one. Change the key to E, take the organ
   out, and make it. Play it, leave the guitar out.
4. **Listen**: one song in each style, in two keys, on headphones and through the pedal.
5. **Cancel** while it is made: no song is listed and no `.tmp-` folder is left.
6. **Offline**: with the network off, make a plan already shown.
7. **Own app**: offer a song and a loop from a connected assistant app.
8. **Loop**: "a 4 bar rock drum loop at 120", and one of the whole band. Let each go round for a minute, leave a part
   out while it plays, save it as WAV and repeat it in another program.
9. **No pedal**: 1 to 3 and the making of 8 with no pedal connected.
10. Do 2 to 8 on Windows and on an Intel Mac.
