"""Decode and annotate a Ruida .rd file (command names from MeerK40t's rdjob.py, MIT)."""
import sys
from rd_codec import unscramble, tokens
def u35(b): v=0
def s35(d):
    v=0
    for x in d: v=(v<<7)|x
    return v-(1<<35) if v>=(1<<34) else v
def u14(d): return (d[0]<<7)|d[1]
def s14(d):
    v=u14(d); return v-(1<<14) if v>=(1<<13) else v
def mm(d): return round(s35(d)/1000,3)
def pw(d): return round(u14(d)*100/16383,2)
NAMES={
 b'\xd8\x12':'REF_POINT_0 (current position)', b'\xd8\x10':'REF_POINT_2 (machine zero)', b'\xd8\x11':'REF_POINT_1 (anchor)',
 b'\xd8\x00':'START_PROCESS', b'\xe6\x01':'SET_ABSOLUTE', b'\xf0':'REF_POINT_SET', b'\xf1\x02':'ENABLE_BLOCK_CUTTING',
 b'\xf1\x03':'DISPLAY_OFFSET', b'\xf1\x00':'ELEMENT_MAX_INDEX', b'\xf1\x01':'ELEMENT_NAME_MAX_INDEX',
 b'\xe7\x00':'BLOCK_END', b'\xe7\x03':'PROCESS_TOP_LEFT', b'\xe7\x04':'PROCESS_REPEAT', b'\xe7\x05':'ARRAY_DIRECTION',
 b'\xe7\x06':'FEED_REPEAT', b'\xe7\x07':'PROCESS_BOTTOM_RIGHT', b'\xe7\x08':'ARRAY_REPEAT', b'\xe7\x0a':'FEED_INFO',
 b'\xe7\x0b':'ARRAY_EN_MIRROR_CUT', b'\xe7\x13':'ARRAY_MIN_POINT', b'\xe7\x17':'ARRAY_MAX_POINT', b'\xe7\x23':'ARRAY_ADD',
 b'\xe7\x24':'ARRAY_MIRROR', b'\xe7\x38':'SET_FEED_AUTO_PAUSE', b'\xe7\x50':'DOCUMENT_MIN_POINT', b'\xe7\x51':'DOCUMENT_MAX_POINT',
 b'\xe7\x52':'PART_MIN_POINT', b'\xe7\x53':'PART_MAX_POINT', b'\xe7\x54':'PEN_OFFSET', b'\xe7\x55':'LAYER_OFFSET',
 b'\xe7\x60':'SET_CURRENT_ELEMENT_INDEX', b'\xe7\x61':'PART_MIN_POINT_EX', b'\xe7\x62':'PART_MAX_POINT_EX',
 b'\xc9\x02':'SPEED_LASER_1', b'\xc9\x04':'SPEED_LASER_1_PART', b'\xc9\x03':'SPEED_AXIS', b'\xc9\x06':'SPEED_AXIS_MOVE',
 b'\xc6\x01':'MIN_POWER_1', b'\xc6\x02':'MAX_POWER_1', b'\xc6\x21':'MIN_POWER_2', b'\xc6\x22':'MAX_POWER_2',
 b'\xc6\x31':'MIN_POWER_1_PART', b'\xc6\x32':'MAX_POWER_1_PART', b'\xc6\x41':'MIN_POWER_2_PART', b'\xc6\x42':'MAX_POWER_2_PART',
 b'\xc6\x12':'LASER_ON_DELAY', b'\xc6\x13':'LASER_OFF_DELAY', b'\xc6\x10':'LASER_INTERVAL', b'\xc6\x50':'THROUGH_POWER_1',
 b'\xca\x01\x00':'LAYER_END', b'\xca\x01\x10':'LASER_DEVICE_0', b'\xca\x01\x13':'AIR_ASSIST_ON', b'\xca\x01\x12':'AIR_ASSIST_OFF',
 b'\xca\x01\x30':'EN_LASER_2_OFFSET_0', b'\xca\x01\x01':'WORK_MODE_1', b'\xca\x01\x03':'WORK_MODE_3',
 b'\xca\x02':'LAYER_NUMBER_PART', b'\xca\x03':'EN_LASER_TUBE_START', b'\xca\x06':'LAYER_COLOR_PART', b'\xca\x10':'EN_EX_IO',
 b'\xca\x22':'MAX_LAYER_PART', b'\xca\x41':'WORK_MODE_PART', b'\xca\x30':'U_FILE_ID',
 b'\xe5\x05':'SET_FILE_SUM', b'\xd7':'END_OF_FILE', b'\xea':'ARRAY_START', b'\xeb':'ARRAY_END',
 b'\x88':'MOVE_ABS_XY', b'\x89':'MOVE_REL_XY', b'\x8a':'MOVE_REL_X', b'\x8b':'MOVE_REL_Y',
 b'\xa8':'CUT_ABS_XY', b'\xa9':'CUT_REL_XY', b'\xaa':'CUT_REL_X', b'\xab':'CUT_REL_Y',
}
def name(t):
    for k in sorted(NAMES,key=len,reverse=True):
        if t.startswith(k): return NAMES[k],len(k)
    return '??',1
def decode(t):
    n,k=name(t); a=t[k:]
    if n in ('MOVE_ABS_XY','CUT_ABS_XY') or n.endswith('POINT') or n.endswith('POINT_EX') and False: pass
    if n in ('MOVE_ABS_XY','CUT_ABS_XY','PROCESS_TOP_LEFT','PROCESS_BOTTOM_RIGHT','DOCUMENT_MIN_POINT','DOCUMENT_MAX_POINT','ARRAY_MIN_POINT','ARRAY_MAX_POINT','ARRAY_ADD','DISPLAY_OFFSET','FEED_REPEAT'):
        return n, (mm(a[:5]),mm(a[5:10]))
    if n in ('PART_MIN_POINT','PART_MAX_POINT','PART_MIN_POINT_EX','PART_MAX_POINT_EX'): return n,(a[0],mm(a[1:6]),mm(a[6:11]))
    if n in ('MOVE_REL_XY','CUT_REL_XY'): return n,(s14(a[:2])/1000,s14(a[2:4])/1000)
    if n in ('MOVE_REL_X','MOVE_REL_Y','CUT_REL_X','CUT_REL_Y'): return n,(s14(a[:2])/1000,)
    if n=='SPEED_LASER_1_PART': return n,(a[0],s35(a[1:6])/1000)
    if n in ('SPEED_LASER_1','SPEED_AXIS','SPEED_AXIS_MOVE'): return n,(s35(a[:5])/1000,)
    if n.endswith('_PART') and 'POWER' in n: return n,(a[0],pw(a[1:3]))
    if 'POWER' in n: return n,(pw(a[:2]),)
    if 'DELAY' in n or n=='LASER_INTERVAL': return n,(s35(a[:5])/1000,)
    if n=='LAYER_COLOR_PART': return n,(a[0],hex(s35(a[1:6])))
    if n in ('PEN_OFFSET','LAYER_OFFSET'): return n,(a[0],mm(a[1:6]))
    return n,a.hex(' ')
if __name__=='__main__':
    d=unscramble(open(sys.argv[1],'rb').read())
    for t in tokens(d): print(t[:3].hex(' ').ljust(9), *decode(t))
