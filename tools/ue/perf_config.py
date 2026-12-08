"""Lumen City (Unreal): settings for a 6 GB RTX 3050 at 1080p, 50-60 fps with good quality.
Writes the project's default scalability and renderer settings.   python perf_config.py <project dir>"""
import os
import re
import sys

P = sys.argv[1]
C = os.path.join(P, 'Config')


def set_section(path, section, values):
    s = open(path).read() if os.path.isfile(path) else ''
    head = f'[{section}]'
    body = '\n'.join(f'{k}={v}' for k, v in values.items())
    if head in s:
        # drop old keys we set, then append ours at the end of the section
        start = s.index(head) + len(head)
        m = re.search(r'\n\[', s[start:])
        end = start + m.start() if m else len(s)
        lines = [l for l in s[start:end].split('\n') if l.split('=')[0].strip() not in values]
        s = s[:start] + '\n'.join(lines).rstrip('\n') + '\n' + body + '\n' + s[end:]
    else:
        s = s.rstrip('\n') + f'\n\n{head}\n{body}\n'
    open(path, 'w').write(s)


# renderer: TSR upscaling from ~70 %, Lumen kept (software, medium-high), lighter virtual shadows, Nanite a little coarser
set_section(f'{C}/DefaultEngine.ini', 'SystemSettings', {
    'r.AntiAliasingMethod': '4',
    'r.TSR.History.ScreenPercentage': '100',
    'r.Nanite.MaxPixelsPerEdge': '1.5',
    'r.Shadow.Virtual.SMRT.RayCountDirectional': '4',
    'r.Shadow.Virtual.SMRT.SamplesPerRayDirectional': '2',
    'r.Shadow.Virtual.ResolutionLodBiasDirectional': '0.5',
    'r.Lumen.ScreenProbeGather.ScreenTraces.HZBTraversal.FullResDepth': '0',
    'r.Lumen.Reflections.DownsampleFactor': '2',
    'r.VolumetricCloud.ViewRaysPerPixel': '2',
    'r.VolumetricFog.GridPixelSize': '16',
    'r.Streaming.PoolSize': '1500',
    'r.MotionBlurQuality': '2',
    'foliage.LODDistanceScale': '0.8',
    't.MaxFPS': '0',
})
set_section(f'{C}/DefaultGameUserSettings.ini', 'ScalabilityGroups', {
    'sg.ResolutionQuality': '70',
    'sg.ViewDistanceQuality': '2',
    'sg.AntiAliasingQuality': '3',
    'sg.ShadowQuality': '2',
    'sg.GlobalIlluminationQuality': '2',
    'sg.ReflectionQuality': '2',
    'sg.PostProcessQuality': '2',
    'sg.TextureQuality': '2',
    'sg.EffectsQuality': '2',
    'sg.FoliageQuality': '2',
    'sg.ShadingQuality': '2',
    'sg.LandscapeQuality': '2',
})
set_section(f'{C}/DefaultGameUserSettings.ini', '/Script/Engine.GameUserSettings', {
    'bUseVSync': 'False',
    'ResolutionSizeX': '1920', 'ResolutionSizeY': '1080',
    'LastUserConfirmedResolutionSizeX': '1920', 'LastUserConfirmedResolutionSizeY': '1080',
    'FullscreenMode': '1', 'LastConfirmedFullscreenMode': '1', 'PreferredFullscreenMode': '1',
    'FrameRateLimit': '0.000000',
})
# the game opens on the city, not the template level
set_section(f'{C}/DefaultEngine.ini', '/Script/EngineSettings.GameMapsSettings', {
    'GameDefaultMap': '/Game/NYC/Maps/NYC_Midtown.NYC_Midtown',
    'EditorStartupMap': '/Game/NYC/Maps/NYC_Midtown.NYC_Midtown',
})
print('PERF CONFIG OK')
