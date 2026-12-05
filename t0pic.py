# t0pic - pic.t0.vc
# MIT License

import random
import string
import requests

from flask import abort, Flask, request, redirect
from pathlib import Path
from PIL import Image, ImageSequence

app = Flask(__name__)
DATA_FOLDER = Path('data')
MAX_SIZE = 1920
PORT = 5003
URL = 'https://pic.t0.vc'
POST_PARAM = 'pic'
MAX_FILE_SIZE = 16 * 1024 * 1024  # 16 MB

def controller_message(message):
    print('Sending controller message: ' + message)
    payload = dict(pic=message)
    r = requests.post('https://tbot.tanner.vc/message', data=payload, timeout=5)
    if r.status_code == 200:
        return True
    else:
        print('Unable to communicate with controller!')
        return False


def help():
    form = (
        f'<form action="{URL}" method="POST" accept-charset="UTF-8" enctype="multipart/form-data">'
        '<input name="web" type="hidden" value="true">'
        f'<input name="{POST_PARAM}" type="file" accept="image/*" />'
        '<br><br><button type="submit">Submit</button></form>'
    )
    return f"""
<meta name="color-scheme" content="light dark" />
<meta name="viewport" content="width=1%" />
<pre>
                        pic.t0.vc
NAME
    t0pic: command line image host.

USAGE
    &lt;image output&gt; | curl -F '{POST_PARAM}=@/dev/stdin' {URL}
    or upload from the web:

{form}

    or paste the image into this page.

DESCRIPTION
    I got sick of imgur not working on mobile, so I built this
    Images are resized to a max dimension of {MAX_SIZE} px
    Don't use this for anything serious

EXAMPLES
    ~$ cat kitten.jpg | curl -F '{POST_PARAM}=@/dev/stdin' {URL}
       {URL}/YXKV.jpg
    ~$ firefox {URL}/YXKV.jpg

    Add this to your .bashrc:

    alias {POST_PARAM}="curl -F '{POST_PARAM}=@/dev/stdin' {URL}"

    Now you can pipe directly into {POST_PARAM}!

SOURCE CODE
    https://github.com/tanner37/t0pic

SEE ALSO
    https://txt.t0.vc
    https://url.t0.vc
</pre>"""

def paste():
    return f"""
    window.addEventListener('paste', e => {{
      const clipboard = e.clipboardData;
      if (!clipboard) return;

      let file = null;
      for (const item of clipboard.items || []) {{
        if (item.kind !== 'file') continue;
        const candidate = item.getAsFile();
        if (candidate && candidate.type.startsWith('image/')) {{
          file = candidate;
          break;
        }}
      }}
      if (!file) {{
        file = Array.from(clipboard.files || []).find(f => f.type.startsWith('image/'));
      }}
      if (!file) return;

      e.preventDefault();
      const form = new FormData();
      form.append('{POST_PARAM}', file, file.name || 'pasted-image');
      fetch('/', {{
          method: 'POST',
          body: form
        }})
        .then(r => {{
          if (!r.ok) throw new Error(`Upload failed (${{r.status}})`);
          return r.text();
        }})
        .then(u => window.location = u.trim())
        .catch(e => alert(e.message));
    }});
"""

def new_id():
    return ''.join(random.choice(string.ascii_uppercase) for _ in range(4))

@app.route('/', methods=['GET'])
def index():
    return f'<html><script>{paste()}</script><body>{help()}</body></html>'

@app.route('/', methods=['POST'])
def new():
    try:
        if 'pic' not in request.files or request.files['pic'].filename == '':
            print('No file part')
            abort(400)

        pic = request.files['pic']

        if pic.mimetype not in ['image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/avif', 'application/octet-stream']:
            print(f'Unsupported image format: {pic.mimetype}')
            abort(400)

        if pic.seek(0, 2) > MAX_FILE_SIZE:  # Move to end to get file size
            print(f'File size exceeds maximum allowed limit: {pic.tell()} bytes')
            abort(413)
        pic.seek(0)  # Reset file pointer

        nid = new_id()
        while nid in [p.stem for p in DATA_FOLDER.iterdir()]:
            nid = new_id()

        pic = Image.open(pic.stream)
        original_width, original_height = pic.size
        print(f'Image dimensions before resize: {original_width}x{original_height}')

        if pic.size == (999, 999):
            return 'Please stop uploading these screenshots', 400

        if pic.format == 'PNG':
            ext = '.png'
        elif pic.format == 'JPEG':
            ext = '.jpg'
        elif pic.format == 'GIF':
            ext = '.gif'
        elif pic.format == 'WEBP':
            ext = '.webp'
        elif pic.format == 'AVIF':
            ext = '.avif'
        else:
            print(f'Unsupported image format: {pic.format}')
            abort(400)

        filename = nid + ext
        output_path = DATA_FOLDER / filename
        if pic.format in ('GIF', 'WEBP', 'AVIF') and getattr(pic, 'is_animated', False):
            frames = []
            durations = []
            disposals = []
            for frame in ImageSequence.Iterator(pic):
                frame = frame.copy()
                frame.thumbnail([MAX_SIZE, MAX_SIZE], Image.Resampling.LANCZOS)
                frames.append(frame)
                durations.append(frame.info.get('duration', 0))
                disposals.append(getattr(pic, 'disposal_method', 0))

            save_options = {
                'save_all': True,
                'append_images': frames[1:],
                'duration': durations,
            }
            if 'loop' in pic.info:
                save_options['loop'] = pic.info['loop']
            if pic.format == 'WEBP' and 'background' in pic.info:
                save_options['background'] = pic.info['background']
            if pic.format == 'GIF' and any(disposals):
                save_options['disposal'] = disposals
            frames[0].save(output_path, **save_options)
            image_size = frames[0].size
        else:
            pic.thumbnail([MAX_SIZE, MAX_SIZE], Image.Resampling.LANCZOS)
            pic.save(output_path)
            image_size = pic.size

        print(f'Adding pic {nid}{ext}')

        url = f'{URL}/{nid}{ext}'

        if image_size != (300, 150):
            msg = 'New t0pic:\n\n' + url
            controller_message(msg)

        if 'web' in request.form:
            return redirect(url)
        else:
            return f'{url}\n'
    except Exception as e:
        print(f'Error processing image upload: {e}')
        abort(400)

if __name__ == '__main__':
    if not DATA_FOLDER.exists():
        DATA_FOLDER.mkdir(parents=True)
    app.run(port=PORT, debug=False)
