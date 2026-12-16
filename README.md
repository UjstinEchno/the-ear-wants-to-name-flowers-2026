# The Ear Wants to Name Flowers v.01

Sonoscopus 2. Installed at Gallery ARKA, Vilnius, December 2026.

“When poetry is involved, realism is always wrong. Sight is no longer in command; etymology no longer thinks. The ear also wants to name flowers; it wants what it hears to flower, to flower directly, to flower in language” (Bachelard, 1983, p. 194\)

How is sound enhanced, reversed, retrieved and rendered obsolete in the vocal imagination? A thermal printer and a generative text system mutate the morphology of a sonic language corpus assembled over 2 years: sorting, breaking down and rebuilding its component parts until language overheats.

DESCRIPTION:

There's no chaos in reality except in appearance (cf. Leibniz, 1714/1898, §69), because reality already includes within itself this self-articulation. Life is an ecstatic vision of the reality of movement. So many dimensions of meaning. So many spirals of information, and language trying to hold it all together, so much so that it might look like a receipt printer from a distance, spitting an endless stream of configurations and reconfigurations. Sound is a world in which consciousness exists and the ear picks what the tongue fails to plant. New words. New worlds. As Gaston Bachelard wrote, “the ear also wants to name flowers; it wants what it hears to flower, to flower directly, to flower in language” (1942/1983, p. 194). How to nurture this garden?

1. Analyze a corpus of text. These are books on sound I have collected for two years.  
2. Uncover my own conceptual preferences within this corpus.  
3. Map a poetics of sound language in topological space.  
4. Classify and train a machine learning model to identify context.  
5. Create novel language by navigating thematic groupings in embedding space.  
6. Combine syntactic building blocks of words from these contextual groupings and playfully shape this novel language using Oulipian constraints.

   

![][image1]

Five word-embedding models (SGNS, FastText, GloVe, PPMI, LSA with 50 bootstrap runs each) were used to measure where every word sits in relation to seven ontological understandings of what sound is:

an event, a wave, a sensation, an object, a flux, music and a voice.

A thermal printer and a generative text system mutate the morphology of this sonic language: sorting, breaking down and rebuilding its component parts until language overheats (McLuhan.org, 2024). Each printing cycle, 400 words or about half an hour, unfolds the corpus around one of the seven ontological categories selected and a sonic center emerges. 8 printer styles (ordered from most similar, to least similar) represent coherence with the sonic center:

1. Reverse  
2. Size: 3x3  
3. Size: 1x4  
4. Thick Underline  
5. Size: 1x2  
6. Spacing-0  
7. Size: 4x1  
8. Spacing-24

For visual reference, there are two online access points for this embedding space:

1) [https\://ujstinechno.com/space/](https://ujstinechno.com/space/)  
2) [https\://ujstinechno.com/cusp/](https://ujstinechno.com/cusp/)
   
What is uploaded publicly?

| Path | What it is |
|---|---|
| `00-README.md` | The full method: every step of the pipeline, in order |
| `01-scripts/` | The pipeline, every line commented |
| `07-printing/` | The printer's ESC/POS reference and specimen scripts (SHUAIGUO POS-8370, 80 mm) |
| `14-printer-kit-linux-13122026/` | The printer as installed: scripts, word tables, and the gallery service (`08-gallery/`) |
| `12-visuals/` | The style key and a receipt of morpheme coinages, drawn from the printer's own bytes |

What is not uploaded?

The books themselves, the training text, the trained models and the print logs.

# **Troubleshooting the Printer**

The most important thing to know is that when the printer starts to beep (LOUDLY) it needs a new roll of receipt paper.

## To replace the paper:

1. Find the latch on the left side of the printer  
2. Press the latch  
3. The lid will open and the Printer will beep in an annoying fashion until you enter the new reel of receipt paper  
4. Turn the receipt paper so lede can be pull up over the front of the Printer  
5. Close the lid  
6. The Printer will start printing  
7. Wait a few minutes and pull the receipt paper over the metal cage.  
8. Thread the end through the white loop on the right.  
9. Let it fall to the floor.

## To start the print cycle:

1. Hold the power button on the front of the computer till the light turns on.  
2. Wait 2 minutes.  
3. Flip the power switch on the back of the printer to its “on” position.  
4. Wait for a blue light to appear on the front.  
5. The Printer is set to print automatically during normal business hours for the gallery. These can be changed. They are currently set to:  
   1. MON=closed  
   2. TUE=closed  
   3. WED=12:00-20:00  
   4. THU=12:00-20:00  
   5. FRI=12:00-20:00  
   6. SAT=12:00-17:00  
   7. SUN=12:00-17:00

## To end the print cycle:

1. Press the power button on the back of the printer to turn it off.  
2. Hold the power button on the front of the computer to turn it off.

## To troubleshoot editable variables for the printer:

1. Connect to the PC with an ethernet cable.  
2. Mac: Go to System Settings  
   1. General  
   2. Sharing  
   3. Internet Sharing \- Click the (i)  
   4. Turn on your ethernet connection  
      1. If you can't select anything, turn off Internet Sharing and select the correct ethernet connection ... then turn Internet Sharing back on  
   5. Open Terminal  
3. In Terminal \- (copy everything within the quotations, but not the quotations)  
4. type: "ssh misc@misc-linux.local" and press Enter  
5. type: "cd 14-printer-kit-linux-13122026" and press Enter  
6. type: "nano 08-gallery/gallery.conf" and press Enter  
7. In this menu you can change necessary variables by using the arrow keys, the delete key and re-typing new variables. The most important variable is the schedule of the gallery.  
   1. For example, "WED=12:00-20:00" could become "WED=10:00-17:00," etc.  
8. Save with "Ctrl" and "O"  
9. Press Enter to Save  
10. Exit with "Ctrl" and "X"  
11. Type: "sudo systemctl restart ear-printer" to restart with the changed variables  
12. Enter password: "lmta.2026" and press Enter

## In case of terminal failure:

1. You can manually start the process on the linux via another computer. Type: “python3 01-scripts/05\_print\_stream.py \--backend file \--out /dev/usb/lp0 \--mix ramp \--rate 0.25 \--air 96” to trigger the default style.  
2. Here is what can be changed. These are ARGS (or settings) for the printer.  
3. “--backend file” and “--out /dev/usb/lp0” must run. They communicate directly with the printer and initiate the process.  
4. “--mix” determines the printing cycle. Currently it is set to “ramp.” The syntax is:   
   1. “--map ramp” \- this is the most experimental version (dated December 13th) which increases the remix rate of the words by combining morphemes and running them through nine constraints. Eight are Oulipo constraints. One is mine. They are as follows:  
      1. Univocalism \- Only one vowel is used  
      2. Lipogram \- One letter is avoided.  
      3. Prisoner \- Letters that break the line of text are ignored: *b,d,f,g,h,j,k,l,p,q,t & y* are all invalid.  
      4. Beau-Present \- Only letters from the title of the piece are used.  
      5. N+7 \- Each word is replaced by the 7th word after it. This works in two ways: in the alphabetical word set (dictionary) or among its nearest neighbours in one of the five models (context).  
      6. Slenderizing \- One letter is taken out of every word.  
      7. Eye-rhymes \- “rough / tough”… words that look like they rhyme visually are grouped into pairs  
      8. Preverbs \- Sentences are grouped into pairs using hinge words as inflection points: is, are, like, as.  
      9. Morpheme \- Not an Oulipo Constraint. Words are combined using the syntactic analysis carried out earlier in the model training.   
5.  “--rate” determines how frequently a new word is chosen. The rate is a frequency in words per second, like hertz. 1 word divided by a frequency.   
   1. It is set to “0.25” by default. This is one word every four seconds. “0.20” would be one word every two seconds. “0.10” would be one word every ten seconds.   
   2. If the printer seems to be eating too much paper, change it to a lower value. I tested this “0.25” value with an 800m roll and it split the difference between longevity and intrigue for the observer.  
6. “--air” determines vertical space between lines. The printer waits for a line to be produced before printing. Lines are cued up and the printer enacts the rate. The printer measures this space in dots.   
   1. For simplicity sake, 8 dots \= 1 mm. “--air 96” corresponds to about 12mm of space in between lines.   
   2. Once again, if the printer overheats or eats up too much paper, increasing this number can modify the operation.  
7. Additional variables:  
   1. “--cycle” defines the percentage of words remixed by the operation. One cycle is set to 400 words currently. In a perfect world, every 27 minutes the printer would complete one cycle at the current “--rate 0.25” of one word every four seconds. 400 words should run about 20 cycles over 9 hours. This is an imperfect process, so it is subject to slight fluctuations. The printer will beep when it is out of paper, so it is clear when it needs to be refilled.  
   2. “--run” defines the number of words per Oulipo constraint. 24 words per constraint is the default.  
   3. “--gap” defines horizontal space. It is set to 3\.  
   4. “--styles” define the font, weight, etc by how close the Neural Network contextually determines the word is to its sound center. The printer cycles through each of these 7 sound centers in order. Those concepts of sound are as follow:  
      1. *SOUND IS AN EVENT*  
      2. *SOUND IS A WAVE*  
      3. *SOUND IS A SENSATION*  
      4. *SOUND IS AN OBJECT*  
      5. *SOUND IS A FLUX*  
      6. *SOUND IS MUSIC*  
      7. *SOUND IS VOICE*     
   5. “--walk” determines how often one word is a direct neighbor (determined by the text which this network was trained on) of the word directly preceding it. The percentage change is set to “--walk 0.6” by default.  
   6. “--phase” determines the length of an early concept adopted from Marshal Macluhan: the tetrad. The default is set to 40 words per tetrad. These four modes are as follows:  
      1. *What does the medium enhance or intensify?*  
      2. *What does the medium make obsolete or displace?*  
      3. *What does the medium retrieve or recover from the past?*  
      4. *What does the medium reverse or flip into when pushed to its extreme?*

## To make sure the computer turns off and on automatically

1. Type: sudo rtcwake \-m off \-s 120” and press Enter  
2. Wait 2 minutes for the computer to cycle power on and off  
3. After it reboots, type “ssh [misc@misc-linux.local](mailto:misc@misc-linux.local)” and press Enter  
4. Type: “arka-power status” and press Enter  
5. Check the hours. Change if necessary\!  
6. If you want to keep the PC on after closing for any reason:  
   1. Type: sudo “systemctl stop arka-power.timer” and press Enter  
   2. The automatic hours return the next time the PC starts  
7. If you want to turn the automatic on/off behavior off completely:  
   1. Type: “sudo systemctl disable \--now arka-power.timer” and press Enter  
   2. To turn it back on, type: “sudo systemctl enable \--now arka-power.timer” and press Enter 

## To check the printer service:

1. Connect to the PC with the ethernet cable (see "To troubleshoot editable variables for the printer", steps 1–2)  
2. Open Terminal  
3. type: "ssh misc@misc-linux.local" and press Enter  
4. Enter the password and press Enter  
5. type: "systemctl cat ear-printer \| grep \-E 'User\|ExecStart'" and press Enter  
6. The Terminal shows two lines:  
   1. "User=misc"  
   2. "ExecStart=…/14-printer-kit-linux-13122026/01-scripts/gallery.py"  
7. If both look like this, the service is correct. Nothing else is needed

*If it shows "justin" or "print.py" instead:*

1. type: "cd 14-printer-kit-linux-13122026" and press Enter  
2. type: "sh 08-gallery/install.sh" and press Enter  
3. Enter the password and press Enter  
4. The last line should say "Installed. Switch the printer on and it prints; switch it off and it waits."  
5. Repeat steps 5–6 to check again

*To test that it waits for the printer:*

1. Switch the printer off  
2. type: "sudo reboot" and press Enter  
3. Wait 2 minutes, then type: "ssh misc@misc-linux.local" and press Enter to reconnect  
4. type: "tail \-5 14-printer-kit-linux-13122026/05-print-logs/gallery-launcher.log" and press Enter  
5. The last line should say it's waiting for the printer

Switch the printer on. It should start printing within a few seconds

