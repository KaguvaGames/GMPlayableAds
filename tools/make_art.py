"""Makes the demo's font (Google's Noto Sans, SIL Open Font License) and the self-test's picture, sound and included files.
    python tools/make_art.py <NotoSans[wdth,wght].ttf> [ffmpeg]     from https://github.com/google/fonts/tree/main/ofl/notosans
then python tools/gen_project.py. Needs Pillow; ffmpeg comes with GameMaker."""
import math, os, struct, subprocess, sys, wave
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gmplayable import pack
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, "source", "GMPlayableAds_gml")


def put(path, text):
    path = os.path.join(G, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", newline="\n", encoding="utf-8").write(text)


# ---- the font: 64 pixels high, capitals, digits and what the demo and the test write
NAME, PX, ASC, HEIGHT, SIDE = "fnt_demo", 64, 68, 86, 512
font = ImageFont.truetype(sys.argv[1], PX)
font.set_variation_by_axes([800 if a["name"] in (b"Weight", "Weight") else a["default"] for a in font.get_variation_axes()])
im = Image.new("L", (SIDE, 2048), 0)
x = y = 1
rows = []
for c in range(32, 127):
    ch = chr(c)
    l, _, r, _ = font.getbbox(ch, anchor="ls")
    w = max(1, r - l)
    if x + w + 2 > SIDE:
        x, y = 1, y + HEIGHT + 1
    ImageDraw.Draw(im).text((x - l, y + ASC), ch, font=font, fill=255, anchor="ls")
    rows.append('    "%d":{"character":%d,"h":%d,"offset":%d,"shift":%d,"w":%d,"x":%d,"y":%d,},' % (c, c, HEIGHT, l, round(font.getlength(ch)), w, x, y))
    x += w + 2
im = im.crop((0, 0, SIDE, y + HEIGHT + 1))
out = Image.new("LA", im.size, (255, 0))
out.putalpha(im)
os.makedirs(os.path.join(G, "fonts", NAME), exist_ok=True)
out.convert("RGBA").save(os.path.join(G, "fonts", NAME, NAME + ".png"), optimize=True)
put("fonts/%s/%s.yy" % (NAME, NAME), '''{
  "$GMFont":"",
  "%%Name":"%s",
  "AntiAlias":1,
  "applyKerning":0,
  "ascender":%d,
  "ascenderOffset":0,
  "bold":false,
  "canGenerateBitmap":false,
  "charset":0,
  "first":0,
  "fontName":"Noto Sans",
  "glyphOperations":0,
  "glyphs":{
%s
  },
  "hinting":0,
  "includeTTF":false,
  "interpreter":0,
  "italic":false,
  "kerningPairs":[],
  "last":0,
  "lineHeight":%d,
  "maintainGms1Font":false,
  "name":"%s",
  "parent":{"name":"Demo","path":"folders/Demo.yy",},
  "pointRounding":0,
  "ranges":[{"lower":32,"upper":126,},],
  "regenerateBitmap":false,
  "resourceType":"GMFont",
  "resourceVersion":"2.0",
  "sampleText":"abcdef ABCDEF 0123456789",
  "sdfSpread":8,
  "size":%.1f,
  "styleName":"ExtraBold",
  "textureGroupId":{"name":"Default","path":"texturegroups/Default",},
  "TTFName":"",
  "usesSDF":false,
}''' % (NAME, ASC, "\n".join(rows), HEIGHT, NAME, PX * .75))

# ---- the test's sprite: four coloured squares, to see that the colours arrive
pic = Image.new("RGBA", (32, 32))
for (a, b, c) in ((0, 0, (255, 0, 0, 255)), (16, 0, (0, 255, 0, 255)), (0, 16, (0, 0, 255, 255)), (16, 16, (255, 255, 0, 255))):
    pic.paste(c, (a, b, a + 16, b + 16))
F, L = "0c0ba8a6-1111-4a6e-9d0b-6b1f3f3a0001", "0c0ba8a6-2222-4a6e-9d0b-6b1f3f3a0002"
for p in ("sprites/spr_test/%s.png" % F, "sprites/spr_test/layers/%s/%s.png" % (F, L), "datafiles/test/test_picture.png"):
    os.makedirs(os.path.dirname(os.path.join(G, p)), exist_ok=True)
    pic.save(os.path.join(G, p), optimize=True)
put("sprites/spr_test/spr_test.yy", '''{
  "$GMSprite":"v2",
  "%Name":"spr_test",
  "bboxMode":0,
  "bbox_bottom":31,
  "bbox_left":0,
  "bbox_right":31,
  "bbox_top":0,
  "collisionKind":1,
  "collisionTolerance":0,
  "DynamicTexturePage":false,
  "edgeFiltering":false,
  "For3D":false,
  "frames":[
    {"$GMSpriteFrame":"v1","%Name":"FRAME","name":"FRAME","resourceType":"GMSpriteFrame","resourceVersion":"2.0",},
  ],
  "gridX":0,
  "gridY":0,
  "height":32,
  "HTile":false,
  "layers":[
    {"$GMImageLayer":"","%Name":"LAYER","blendMode":0,"displayName":"default","isLocked":false,"name":"LAYER","opacity":100.0,"resourceType":"GMImageLayer","resourceVersion":"2.0","visible":true,},
  ],
  "name":"spr_test",
  "nineSlice":null,
  "origin":0,
  "parent":{"name":"Demo","path":"folders/Demo.yy",},
  "preMultiplyAlpha":false,
  "resourceType":"GMSprite",
  "resourceVersion":"2.0",
  "sequence":{
    "$GMSequence":"v1",
    "%Name":"spr_test",
    "autoRecord":true,
    "backdropHeight":768,
    "backdropImageOpacity":0.5,
    "backdropImagePath":"",
    "backdropWidth":1366,
    "backdropXOffset":0.0,
    "backdropYOffset":0.0,
    "events":{"$KeyframeStore<MessageEventKeyframe>":"","Keyframes":[],"resourceType":"KeyframeStore<MessageEventKeyframe>","resourceVersion":"2.0",},
    "eventStubScript":null,
    "eventToFunction":{},
    "length":1.0,
    "lockOrigin":false,
    "moments":{"$KeyframeStore<MomentsEventKeyframe>":"","Keyframes":[],"resourceType":"KeyframeStore<MomentsEventKeyframe>","resourceVersion":"2.0",},
    "name":"spr_test",
    "playback":1,
    "playbackSpeed":30.0,
    "playbackSpeedType":0,
    "resourceType":"GMSequence",
    "resourceVersion":"2.0",
    "seqHeight":32.0,
    "seqWidth":32.0,
    "showBackdrop":true,
    "showBackdropImage":false,
    "timeUnits":1,
    "tracks":[
      {"$GMSpriteFramesTrack":"","builtinName":0,"events":[],"inheritsTrackColour":true,"interpolation":1,"isCreationTrack":false,"keyframes":{"$KeyframeStore<SpriteFrameKeyframe>":"","Keyframes":[
            {"$Keyframe<SpriteFrameKeyframe>":"","Channels":{
                "0":{"$SpriteFrameKeyframe":"","Id":{"name":"FRAME","path":"sprites/spr_test/spr_test.yy",},"resourceType":"SpriteFrameKeyframe","resourceVersion":"2.0",},
              },"Disabled":false,"id":"0c0ba8a6-3333-4a6e-9d0b-6b1f3f3a0003","IsCreationKey":false,"Key":0.0,"Length":1.0,"resourceType":"Keyframe<SpriteFrameKeyframe>","resourceVersion":"2.0","Stretch":false,},
          ],"resourceType":"KeyframeStore<SpriteFrameKeyframe>","resourceVersion":"2.0",},"modifiers":[],"name":"frames","resourceType":"GMSpriteFramesTrack","resourceVersion":"2.0","spriteId":null,"trackColour":0,"tracks":[],"traits":0,},
    ],
    "visibleRange":null,
    "volume":1.0,
    "xorigin":0,
    "yorigin":0,
  },
  "swatchColours":null,
  "swfPrecision":0.5,
  "textureGroupId":{"name":"Default","path":"texturegroups/Default",},
  "type":0,
  "VTile":false,
  "width":32,
}'''.replace("FRAME", F).replace("LAYER", L))

# ---- the test's sound: 1.5 s of one tone, streamed like music
d = os.path.join(G, "sounds", "snd_test")
os.makedirs(d, exist_ok=True)
with wave.open(os.path.join(d, "tmp.wav"), "wb") as f:
    f.setnchannels(1)
    f.setsampwidth(2)
    f.setframerate(22050)
    f.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * 440 * i / 22050))) for i in range(33075)))
ff = sys.argv[2] if len(sys.argv) > 2 else pack.find_ffmpeg("")
subprocess.run([ff, "-y", "-v", "error", "-i", os.path.join(d, "tmp.wav"), "-c:a", "libvorbis", "-b:a", "48k", "-map_metadata", "-1", os.path.join(d, "snd_test.ogg")], check=True)
os.remove(os.path.join(d, "tmp.wav"))
put("sounds/snd_test/snd_test.yy", '''{
  "$GMSound":"v2",
  "%Name":"snd_test",
  "audioGroupId":{"name":"audiogroup_default","path":"audiogroups/audiogroup_default",},
  "bitDepth":1,
  "channelFormat":0,
  "compression":3,
  "compressionQuality":4,
  "conversionMode":0,
  "duration":1.5,
  "exportDir":"",
  "name":"snd_test",
  "parent":{"name":"Demo","path":"folders/Demo.yy",},
  "preload":false,
  "resourceType":"GMSound",
  "resourceVersion":"2.0",
  "sampleRate":44100,
  "soundFile":"snd_test.ogg",
  "volume":1.0,
}''')
put("datafiles/test_words.txt", "ready steady go\nzażółć 日本 🙂\n")
