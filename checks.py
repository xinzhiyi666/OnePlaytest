"""Check committed snapshots, never checkout a running Unity workspace."""
import re
FLOW='Chapter1Beginning CheckSpiritConsole CheckSecurityTerminal GoToBeach TravelToBeach EchoJoined BeachArrivalComplete ReturnHome CheckHomeTerminal ReturnToHangar SacredActivated BoardSacred Chapter2Beginning'.split()
def check(read):
    faults=[]
    pc=read('ProjectSettings/EditorBuildSettings.asset')
    xr=read('Assets/Settings/Build Profiles/Android_XR.asset')
    if 'm_OverrideGlobalSceneList: 1' not in xr or 'PROJECT_ETERNAL_XR' not in xr:faults.append('XR profile')
    for platform,paths in [('PC',re.findall(r'enabled: 1\s+path: Assets/Scenes/(\w+)\.unity',pc)),('XR',re.findall(r'm_path: Assets/Scenes/(\w+)\.unity',xr))]:
        if paths!=['Bootstrap',platform+'_Player','Environment']:faults.append(platform+' scene order')
    src=read('Assets/Scripts/Story/StoryDebugController.cs')
    states=re.search(r'FineStates\s*=\s*\{([^}]*)\}',src)
    if not states or re.findall(r'StoryState\.(\w+)',states[1])!=FLOW:faults.append('checkpoint list changed')
    return faults

def missing_writers(lines):
    # A source-location heuristic, not control-flow proof.
    found=set(re.findall(r'^\s*GameState\.CurrentState\s*=\s*StoryState\.(\w+)\s*;',lines,re.M))
    return ['no explicit state writer: '+name for name in FLOW if name not in found]
