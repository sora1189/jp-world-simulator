"""09-03: reference-image-relative Nublar paddock candidate locations.

Based on the user-provided manual-v4.1 traced image reference, 938x952 px,
exported 2026-11-27. This is NOT geographic lat/long, surveyed boundaries,
operating fences, paddock allocation, or proof of safety and closure.
No original copyrighted reference image is distributed here.
"""
from .park_operations import ParkOperations

# Centers of bounding boxes of user-traced candidate polygons, rounded
# to one decimal pixel. Names and uncertain flags originate in that file.
AREAS=(
 ('fence-both-01','パラサウロロフス＋ブラキオサウルス（混合候補）',607.8,547.8),
 ('fence-both-02','ティラノサウルス（仮）',655.2,339.6),
 ('fence-both-03','ブラキオサウルス（中央・仮）',527.7,367.4),
 ('fence-both-04','ヴェロキラプトル（東側・通常パドック）',636.5,390.7),
 ('fence-both-05','トリケラトプス（北東・仮）',654.3,241.9),
 ('fence-both-06','バリオニクス',752.1,446.0),
 ('fence-both-07','種類未確認 07',724.2,323.7),
 ('fence-both-08','ガリミムス（仮）',543.7,286.8),
 ('fence-both-09','種類未確認 09',533.3,273.1),
 ('fence-both-10','メトリアカントサウルス（仮）',705.6,237.7),
 ('fence-both-11','プロケラトサウルス',725.3,411.5),
 ('fence-both-12','種類未確認 12',718.0,437.1),
 ('fence-both-13','ヘレラサウルス',475.6,311.2),
 ('fence-both-14','セギサウルス（仮）',580.3,600.9),
 ('fence-both-15','ディロフォサウルス',475.1,413.9),
 ('fence-both-16-south-triceratops','トリケラトプス（南東端・新規区画候補）',592.3,645.0)
)


def nublar_reference_map(gateway):
    gateway.context()
    park=ParkOperations(gateway).overview()
    nublar=next(s for s in park['sites'] if s['site_id']=='nublar')
    return {'site_id':'nublar','coordinate_system':'user_traced_reference_image_pixels',
        'reference_width':938,'reference_height':952,
        'reference_url':'https://lucca2951.wixsite.com/jurassic-field-guide/jurassic-park',
        'original_source':'isla_nublar_paddocks_manual_v4_fixed_v3.json (v4.1, 2026-11-27)',
        'reference_status':'manual_geometry_only_not_physically_certified',
        'background_image_provided':False,'gps_coordinates':False,
        'fence_closure_confirmed':False,
        'areas':[{'id':aid,'name':name,'x':x,'y':y,
                  'placement':'reference_only','species_assignment_confirmed':False,
                  'is_active_game_paddock':False}
                 for aid,name,x,y in AREAS],
        'game_facilities':[{'id':f['entity_id'],'name':f['name'],
                            'status':f['status'],'position_verified':False}
                           for f in nublar['facilities']],
        'site_b_map_available':False,'read_only':True,'api_calls':0}
