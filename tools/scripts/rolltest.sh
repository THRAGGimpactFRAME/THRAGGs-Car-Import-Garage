#!/bin/bash
# rolltest.sh <tag>: does the axle width stay while the car really moves? Joints at rest, rolling, and after it stopped
cd "$(dirname "${BASH_SOURCE[0]}")/../.."; S=tools/scripts/say.sh; J="sus_dw_classic_small_*f wheel_*f hub_*f spacer_sus_*r camber_*r wheel_*r"
WAIT=2 bash $S "probe probe.dll joints $1-rest $J" | grep ^joints; WAIT=1 bash $S "probe probe.dll roll 7" >/dev/null; WAIT=1 bash $S "probe probe.dll joints $1-roll $J" | grep ^joints; sleep 2; WAIT=1 bash $S "probe probe.dll joints $1-after $J" "probe probe.dll wdump $1" | grep ^joints
python -I -c "
import numpy as np,sys; w=np.fromfile('tools/logs/$1.wheel','<f4'); print('physics wheels x', [round(float(w[(k*0x510+0x2b0)//4]),4) for k in range(2)])"
