"""Copy an OrcaSlicer project as if saved with a second plate, as a person's
working project often is, for tests/run.sh: argv[1] in, argv[2] out.
Plain Python."""

import json
import re
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as zi, \
        zipfile.ZipFile(sys.argv[2], "w", zipfile.ZIP_DEFLATED) as zo:
    for n in zi.namelist():
        data = zi.read(n)
        if n == "Metadata/filament_sequence.json":
            seq = json.loads(data)
            seq["plate_2"] = seq.get("plate_1", {})
            data = json.dumps(seq).encode()
        elif n == "Metadata/model_settings.config":
            text = data.decode()
            plate = re.search(r"  <plate>.*?</plate>\n", text, flags=re.S)
            if plate:
                second = re.sub(r'(plater_id" value=")\d+', r"\g<1>2",
                                plate.group(0))
                second = re.sub(r"\s*<model_instance>.*?</model_instance>",
                                "", second, flags=re.S)
                text = text.replace(plate.group(0), plate.group(0) + second)
            data = text.encode()
        zo.writestr(n, data)
