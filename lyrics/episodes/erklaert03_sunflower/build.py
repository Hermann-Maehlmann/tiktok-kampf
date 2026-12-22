"""Writes episode.json for Sunflower."""
import json, os, sys
sys.path.insert(0, "../..")
from align_words import align
caps = """The first | DOUBLE diamond | song in history... | almost | never happened. | It starts | in Chicago. | Producer | Carter Lang | makes a | drum loop, | saves it... |
and never | finishes it. | Later, | in Los Angeles, | Louis Bell | hears | those drums. | They build | a beat, | and call it... | "80s | Instrumental." | Seriously! |
Then, | one night, | Swae Lee | and Post Malone | are in | the studio. | FIVE songs, | already done. | Everybody's | just chilling. | But Swae | wants | ONE more. |
So Louis | plays him | a couple | of beats... | and Swae | just starts | singing. | First | the melody. | Then | the hook. | Then | his verse. | By SIX | in the morning, |
there it is: | Sunflower! | Their managers | pitch it | to a new | Spider-Man movie. | And the hero? | He sings it | to calm | himself down. | Carter thinks: | cool, |
I'll watch it | someday. | When he | finally does? | "No way. | This IS | the movie." | January 2019: | number one! | Five years | later: | TWENTY million | units. |
No single | had EVER | done that. | All because | someone said... | one more. | So... | what did YOU | almost | give up on?""".replace("\n", " ")
W = align(caps.replace("|", " ").split(), "voice_whisper.json")
P = lambda x0, x1, feet, top, head=None, **k: dict(x=[x0, x1], feet=feet, top=top, **({"head": head} if head else {}), **k)
N = lambda x0, x1, h, **k: P(x0, x1, .9, .3, h, sway=0, hop=0, **k)            # head only
S = lambda n, at, cam, pup, **k: dict(img=f"img/s{n:02d}.png", at=at, cam=cam, puppets=pup, **k)
p1 = [P(.08, .94, .87, .33, sway=8, hop=11), N(.1, .5, [.34, .53, .10]), N(.5, .9, [.66, .53, .10])]
p3 = [P(.28, .75, .74, .38, [.53, .48, .14], hop=9)]
p5 = [P(.2, .84, .72, .36, [.5, .48, .14], hop=12)]
p6 = [P(.08, .44, .83, .45, [.28, .50, .10], hop=12), P(.56, .96, .85, .45, [.78, .51, .10], hop=12)]
p7 = [P(.05, .43, .87, .43, [.26, .50, .11]), P(.58, 1.0, .87, .38, [.78, .49, .12])]
p8 = [P(.12, .5, .70, .38, [.42, .43, .10], sway=4, hop=3, nod=6), P(.54, .95, .75, .38, [.78, .44, .10], sway=4, hop=3, nod=6)]
p9 = [P(.12, .57, .87, .31, [.35, .47, .13], hop=24, sway=10), P(.62, .96, .70, .44, [.80, .52, .09], sway=3, hop=2)]
p10 = [P(.1, .62, .88, .4, [.49, .49, .13], hop=11, sway=13)]
p11 = [P(.2, .88, .62, .15, sway=13, hop=6), P(.08, .32, .85, .48, [.21, .54, .09]), P(.70, .97, .85, .48, [.82, .55, .09])]
p13 = [P(.3, .76, .75, .40, [.49, .46, .12], nod=6, hop=5)]
p15 = [P(.3, .74, .80, .42, [.50, .49, .12], hop=9, sway=5, nod=7), P(.5, .84, .46, .22, sway=16, hop=22)]
p16 = [P(.1, .88, .72, .35, hop=20, sway=8), N(.15, .5, [.39, .43, .10]), N(.5, .85, [.62, .43, .10])]
p17 = [P(.33, .70, .53, .35, hop=9, sway=6)]
p18 = [P(.18, .82, .84, .47, sway=6, hop=5), N(.2, .5, [.36, .53, .10]), N(.5, .8, [.63, .53, .10])]
B = lambda t, text, y, size, **k: dict(t=t, text=text, xy=[k.pop("x", .5), y], size=size, **k)
scenes = [
 S(1, 0, [[1.28, .5, .48], [1.08, .5, .52]], p1, fx=["lights"], pivot=[.5, .87]),
 S(2, 2.42, [[1.0, .5, .5], [1.35, .56, .52]], [P(.4, .72, .38, .60, sway=7, hop=0)], box=[.40, .38, .74, .62], pivot=[.45, .42]),
 S(3, 4.35, [[1.0, .5, .5], [1.12, .5, .55]], p3, cut=.745, pivot=[.5, .745]),
 S(3, 5.78, [[1.75, .52, .60], [1.5, .52, .56]], p3, cut=.745, pivot=[.5, .745]),
 S(4, 7.72, [[1.0, .5, .5], [1.7, .60, .54]], [], box=[0, 0, 0, 0], fx=["lights"]),
 S(5, 10.08, [[1.0, .5, .5], [1.1, .5, .52]], p5, big=B(10.6, "L.A.", .20, 400), pivot=[.5, .75]),
 S(5, 11.6, [[1.65, .5, .47], [1.4, .5, .5]], p5, pivot=[.5, .75]),
 S(6, 13.36, [[1.0, .5, .5], [1.1, .5, .52]], p6, big=B(14.66, "80s", .25, 520), pivot=[.5, .84]),
 S(6, 16.15, [[1.8, .29, .56], [1.7, .76, .56]], p6, pivot=[.5, .84]),
 S(7, 17.26, [[1.0, .5, .5], [1.08, .5, .54]], p7, box=[0, .37, 1, 1], pivot=[.5, .88]),
 S(7, 18.34, [[1.8, .28, .56], [1.75, .74, .56]], p7, box=[0, .37, 1, 1], pivot=[.5, .88]),
 S(7, 20.44, [[1.12, .5, .5], [1.0, .5, .5]], p7, box=[0, .37, 1, 1], big=B(20.46, "5 SONGS", .20, 300), pivot=[.5, .88]),
 S(8, 22.18, [[1.05, .5, .5], [1.25, .5, .56]], p8, cap_y=.72, pivot=[.5, .75]),
 S(9, 23.62, [[1.3, .40, .54], [1.05, .5, .5]], p9, big=B(24.38, "1 MORE", .16, 330), pivot=[.4, .88]),
 S(5, 25.48, [[1.5, .5, .5], [1.25, .5, .52]], p5, pivot=[.5, .75]),
 S(10, 27.02, [[1.0, .5, .5], [1.18, .5, .53]], p10, pivot=[.45, .88]),
 S(10, 29.06, [[1.9, .45, .53], [1.7, .5, .51]], p10, pivot=[.45, .88]),
 S(10, 31.02, [[1.3, .5, .55], [1.45, .48, .52]], p10, pivot=[.45, .88]),
 S(11, 32.03, [[2.3, .62, .82], [1.9, .60, .76]], p11, cap_y=.76, cut=.86, pivot=[.5, .86]),
 S(11, 33.32, [[1.35, .5, .62], [1.0, .5, .45]], p11, cut=.86, pivot=[.5, .86], cap_y=.74),
 S(12, 35.32, [[1.25, .35, .60], [1.4, .52, .62]], [P(.08, .64, .77, .49, hop=13, sway=8), P(.66, 1.0, .77, .54, sway=3, hop=3)], pivot=[.5, .77], cap_y=.76),
 S(13, 37.42, [[1.0, .5, .5], [1.35, .5, .50]], p13, pivot=[.5, .85]),
 S(14, 40.38, [[1.3, .5, .47], [1.05, .5, .52]], [P(.12, .92, .88, .32, [.5, .43, .13], hop=15)], pivot=[.5, .88]),
 S(15, 42.95, [[1.0, .5, .5], [1.15, .5, .50]], p15, pivot=[.5, .88]),
 S(15, 44.26, [[1.9, .5, .50], [1.6, .52, .46]], p15, pivot=[.5, .88]),
 S(16, 46.80, [[1.3, .5, .47], [1.05, .5, .5]], p16, cut=.715, fx=["confetti"], big=B(48.28, "#1", .19, 470), pivot=[.5, .715], cap_y=.74),
 S(17, 49.50, [[1.6, .5, .45], [1.0, .5, .5]], p17, fx=["lights"], big=B(50.52, "20 MILLION", .20, 208), pivot=[.5, .53]),
 S(17, 52.18, [[1.9, .5, .47], [1.6, .5, .46]], p17, pivot=[.5, .53]),
 S(9, 54.10, [[1.35, .38, .50], [1.05, .5, .5]], p9, big=B(55.14, "1 MORE", .16, 330), pivot=[.4, .88]),
 S(18, 56.22, [[1.0, .5, .5], [1.35, .5, .58]], p18, th=25, pivot=[.5, .84], cap_y=.74),
 dict(polaroid="img/s18.png", bg="img/s18.png", at=58.75, text="What did you almost give up on?", cta="FOLLOW FOR THE NEXT SONG", cta_at=1.6),
]
for i, s in enumerate(scenes[:-1]):
    s["cap_y"] = s.get("cap_y", .70)
json.dump(dict(song_name="Post Malone & Swae Lee - Sunflower", dur=63.0, voice=dict(file="voice.mp3", offset=.1, words=W), caps=caps,
    title=dict(text="\u201cSUNFLOWER\u201d", sub="explained", spans=[[0, 4.35]]),
    song=dict(file=os.environ["SONG"], start=37.1, gain=.25, outro=[58.8, .45]), scenes=scenes), open("episode.json", "w"), indent=1)
