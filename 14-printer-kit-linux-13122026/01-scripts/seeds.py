"""Hand-built seed lexicon of sound language, by category. Edit freely."""
# ─────────────────────────────────────────────────────────────────────────────
# HAND-MADE WORD LISTS used by step 2. These are judgements, not measurements:
# change any list here and rerun step 2 to see the effect.
# Words inside the triple quotes are a plain space-separated list, so comments
# can only go between the lists, never inside them.
# ─────────────────────────────────────────────────────────────────────────────
#
# SEEDS: the seed lexicon (see the counts printed by step 2) in twelve groups (six until 1 Dec 2026). A seed word gets +3 in the score.
# Each group is a name, then a block of words in triple quotes.
SEEDS = {
 # Onomatopoeia: words that imitate the sound they name (115 words).
 "onomatopoeia": """bang boom buzz click clank clang clatter clink crack crackle crash creak croak crunch
  ding drip fizz flutter gurgle hiss honk hum murmur patter ping plop pop purr rattle rumble rustle
  sizzle slam slap snap splash splatter squeak squeal swish swoosh thud thump tick tinkle twang whack
  whir whirr whoosh zip zing chirp chime chug clap clack clunk growl grunt howl hoot jingle knock moan
  peal rasp roar screech shriek sigh snarl snore sob tap thrum toll trill twitter warble whine whimper
  yelp babble burble chatter drum gong hush shush susurrus susurration cluck coo caw bleat bray neigh
  bark buzzing humming tinkling rumbling rustling crackling murmuring whispering hissing ticking
  thunder clangor clamor clamour din racket""",
 # Sound actions: verbs and nouns for making, hearing or shaping sound (59 words).
 "sound_action": """sound sounding resound resounding echo echoing reverberate reverberating resonate
  resonating ring ringing vibrate vibrating hear hearing heard listen listening listened overhear
  eavesdrop sing singing sang chant chanting intone utter utterance speak whisper shout scream yell cry
  mutter mumble stammer stutter articulate pronounce voice voicing vocalize vocalise call calling
  played playing record recording amplify amplified muffle muted silence silenced hum""",
 # Descriptors: adjectives for how something sounds (64 words).
 "descriptor": """loud loudly quiet quietly soft softly silent noisy shrill piercing deafening muffled
  muted hushed resonant reverberant sonorous strident raucous harsh mellow plangent dissonant consonant
  harmonic harmonious discordant cacophonous cacophony euphonious euphony melodic melodious tuneful
  atonal booming thunderous tinny reedy nasal breathy husky hoarse gravelly guttural sibilant fricative
  plosive staccato legato percussive rhythmic droning faint audible inaudible acoustic aural auditory
  sonic polyphonic monophonic homophonic contrapuntal""",
 # RESONANCE (inbound; formerly "crossmodal"): words that come INTO sound from another
 # sense or domain. A body resonates when outside energy sets it vibrating, but only at the
 # frequencies it is built to answer, so these are the words that found something in sound
 # to vibrate with: touch, sight, taste, temperature, texture (66 words).
 "resonance": """bright dark warm cold cool sharp flat round thick thin heavy light rough smooth hard
  dry wet muddy clear crisp brittle velvety silky grainy granular dense airy spacious deep shallow
  high low rich full empty hollow textured liquid fluid metallic glassy wooden sweet sour bitter fuzzy
  gritty buttery crystalline transparent opaque colourful colorful dull edgy punchy tight loose
  boomy boxy shimmering glittering luminous murky veiled bloom""",
 # The old "technical" group (86 words), split on 1 Dec 2026 into five groups by what makes a word technical.
 # Acoustics: the physics and measurement of sound (30 words).
 "acoustics": """frequency frequencies amplitude harmonics overtone overtones partials fundamental spectrum spectral
  resonance reverberation echoes phase waveform wavelength decibel decibels loudness transient noise noises
  oscillation vibration vibrations acoustics hertz sibilance formant sounds""",
 # Music: terms from music theory and practice (25 words).
 "music": """timbre pitch tone tones tonal tonality bass treble dynamics drone rhythm melody harmony chord chords
  note notes interval glissando crescendo diminuendo tremolo vibrato sonority sonorities""",
 # Signal mediation: technology between the sound and the ear: capturing, storing, shaping and
 # producing a signal (microphone, tape; reverb, delay, distortion, modulation, feedback; the envelope:
 # attack, decay, sustain; sonification). Named "studio" for a few minutes on 1 Dec 2026 (13 words).
 "signal_mediation": """envelope attack decay sustain reverb delay feedback distortion modulation signal microphone tape
  sonification""",
 # Body: the hearing body (6 words).
 "body": """cochlea cochlear eardrum tympanum ear ears""",
 # Listening situation: concepts coined by theorists for a way of listening, or a relation
 # between hearer, sound and source (acousmatic: heard without seeing the cause; Schaeffer, Chion;
 # soundscape, keynote, soundmark: Schafer; audile: Sterne) (12 words).
 "listening_situation": """acousmatic acousmetre acousmêtre soundscape soundscapes keynote soundmark earpoint audition aurality
  audile listening""",
 # Ontology (added 1 Dec 2026): terms that make a claim about what sound IS (an object, an event, a flux,
 # a thing in itself), as in Schaeffer's sound object, O'Callaghan's sound events, Cox's sonic flux.
 # Only sound-specific forms are seeds: general words such as object, event, thing or flux would get the
 # seed boost (+3) everywhere, so tag those by hand in the word sheet (category: ontology) where they earn it.
 "ontology": """sound-object sound-objects sound-event sound-events sound-in-itself""",
 # Practice: the practitioner's voice (added 1 Dec 2026): the people and crafts that make, shape and study sound.
 # Only sound-specific words are seeds; general ones (designer, editor, editing, engineer, mixing, playback,
 # recordings) are tagged by hand in the word sheet (category: practice), so they don't get the +3 boost everywhere.
 "practice": """foley recordist recordists acoustician acousticians dubbing re-recording mixer mixers mastering
  composer composers musician musicians performer performers ethnomusicologist ethnomusicologists""",
 # RADIATION (outbound): words that go OUT from sound into thought, feeling, time, social life
 # and language. Radiation spreads from a source and weakens with distance: in "the tone of her
 # email" the sound has almost faded; in absurd (Latin surdus, deaf), obey (ob-audire, to listen
 # toward) and audit (a hearing of accounts) it has faded completely. Radiation is also heat.
 # Listed LAST on purpose: a word already in a group above keeps that group (echo stays an
 # action, loud a descriptor), so the onomatopoeia pool the remixer uses is unchanged and this
 # group pre-tags only the words that are nowhere else. Direction and word type are different
 # questions; in your sheet, tag radiation by hand wherever the double life is what matters.
 "radiation": """resonate resonates resonated resound resounds resounded echoed echoes overtone
  overtones undertone undertones tone tones harmony harmonious harmonise harmonize disharmony discord
  discordant dissonance dissonant consonance accord unison keynote cadence crescendo refrain chorus
  fanfare clamour clamor outcry rumour rumor murmurs whisper whispers rumblings buzz hush hushed muted
  silenced attune attuned attunement tune tuned untuned chime chimes absurd absurdity obey obedience
  obedient audit audience""",
# End of the seed lexicon.
}
# ANCHORS: 45 words that mark "sound talk". Step 2 counts how often every other
# word appears within 5 words of one of these.
# .split() turns the block into a list of words; set() makes look-ups fast.
ANCHORS = set("""sound sounds sonic sonically hear hears heard hearing listen listens listened listening
 listener listeners noise noises voice voices tone tones timbre ear ears aural auditory acoustic
 acoustics music musical echo echoes resonance resonant silence silent loud quiet sonorous audible
 vibration vibrations pitch soundscape audition aurality""".split())
# ROOTS: 40 word parts that signal sound. A word containing one gets +1.5.
# Each is a text pattern: "^" means the root must begin the word, so "^hum" matches
# "humming" but not "thump". "(?!an|b|…)" means "not followed by": "^hum(?!an…)"
# rules out "human". "(?<!c)" means "not preceded by c": "(?<!c)rumbl" rules out
# "crumble". Roots without "^" may appear anywhere ("phon" in "headphones").
# sound roots: "^" = must start the word, otherwise may appear anywhere
ROOTS = ["phon", "^sono", "^soni", "sonor", "^audi", "acous", "^echo", "reson", "reverb", "tympan",
         "vocal", "^voic", "^cant", "^chant", "cacoph", "euphon", "sympho", "harmon", "melod", "rhythm",
         "noise", "noisy", "timbr", "tonal", "^aural", "^auric", "cochle", "^listen", "^hear(?!t)", "^whisp",
         "murmur", "susurr", "^clang", "(?<!c)rumbl", "rustl", "crackl", "^hum(?!an|b|e|i|or|p)", "^buzz", "^drone", "^loud"]
# STOP: 122 common function words (the, and, of…). They are never candidates.
# A few appear twice ("itself", "own"); repeats are harmless in a set.
STOP = set("""the and of to in a is that it as for this with by be on are not or from at which
 an his but its their they we he she was were has have had been can will would one all more
 also than other such these there what only into its our may so them some when who no
 how if out about even any between both each through itself itself himself herself up then
 those very same first us like way does do itself over most new two where much must could
 should own because while my me your you her him i own within upon without being here
 well just many yet thus whose whom often might since rather perhaps under again""".split())
