using System;
using System.Collections.Generic;
using System.Linq;
using S = StoryState;

var route = new[]{S.Opening,S.Chapter1Beginning,S.CheckSpiritConsole,S.CheckSecurityTerminal,
    S.GoToBeach,S.TravelToBeach,S.EchoJoined,S.BeachArrivalComplete,S.ReturnHome,
    S.CheckHomeTerminal,S.ReturnToHangar,S.SacredActivated,S.BoardSacred,S.Chapter2Beginning};
int[] saves = {0,5,10,20,30,35,40,50,60,65,80,1000,1010,1020};
void Require(bool ok,string why) { if(!ok) throw new Exception(why); }
Require(route.Select(x=>(int)x).SequenceEqual(saves),"save IDs");
Require(GameState.CurrentState==S.Opening,"cold start");
var events = new List<(S,S)>();
void Observe(S from,S to) {
    Require(to==GameState.CurrentState,"stale event");
    events.Add((from,to));
}
GameState.StateChanged+=Observe;
foreach(var state in route.Concat(new[]{S.ReturnHome,S.BoardSacred,S.Chapter2Beginning})) {
    Require(StoryStateUtility.IsChapterBeginning(state)==(state==S.Chapter1Beginning || state==S.Chapter2Beginning),"chapter marker "+state);
    var previous=GameState.CurrentState;
    var count=events.Count;
    GameState.CurrentState=state;
    GameState.CurrentState=state;
    Require(events.Count==count+(previous==state?0:1),"duplicate or missing "+state);
    if(previous!=state) Require(events[^1]==(previous,state),"wrong event "+state);
}
GameState.StateChanged-=Observe;
GameState.CurrentState=S.Opening;
Require(events.Count==16,"unsubscribe");
Console.WriteLine("PASS 14 save IDs, chapter markers, 16 event transitions incl. restore, duplicate suppression and unsubscribe");
