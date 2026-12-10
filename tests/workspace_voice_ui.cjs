/* Microphone lifecycle without recording a user's microphone or installing assets. */
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[2],'utf8');
const nodes=new Map(),calls=[],notices=[],details=[],events={};let recognize,transcribeGate=null,stopped=0,scope='one',browserOutcome='start',availabilityCalls=0,installCalls=0,nativeReady=true;
function node(id){if(!nodes.has(id))nodes.set(id,{value:'Draft',selectionStart:5,selectionEnd:5,disabled:false,hidden:false,setAttribute(){},dispatchEvent(){},focus(){},after(n){nodes.set('#'+n.id,n);}});return nodes.get(id);}
class Speech{
 static async available(){availabilityCalls++;return 'downloadable';}
 static install(){installCalls++;throw Error('Must never download');}
 start(){recognize=this;const result=browserOutcome;queueMicrotask(()=>{if(result==='pending')return;if(result==='start')this.onstart?.();else{this.onerror?.({error:result});this.onend?.();}});}
 stop(){this.onend?.();}abort(){this.onend?.();}
}
Speech.prototype.processLocally=false;
class Recorder{static isTypeSupported(){return true;}constructor(stream,options){this.mimeType=options.mimeType;this.state='inactive';}start(){this.state='recording';}stop(){this.state='inactive';setImmediate(()=>{this.ondataavailable({data:new Blob(['audio'])});this.onstop();});}}
const context={window:{SpeechRecognition:Speech,MediaRecorder:Recorder,addEventListener:(name,fn)=>events[name]=fn},MediaRecorder:Recorder,Blob,Event:class{},
 navigator:{language:'en-US',mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop(){stopped++;}}]})}},location:{hostname:'localhost'},
 document:{createElement:()=>({setAttribute(){}}),addEventListener(){}},$:node,chatScope:()=>scope,esc:v=>v,rememberChatDraft(){},details:(...a)=>details.push(a),notice:(...a)=>notices.push(a),attempt:fn=>Promise.resolve().then(fn),setTimeout,clearTimeout,setInterval,clearInterval,
 state:{data:{workspace:'fixture'}},token:'fixture',fetch:async()=>{},
 FileReader:class{readAsDataURL(blob){assert.ok(blob.size,'Recording sent before its final audio arrived');this.result='data:audio/webm;base64,YXVkaW8=';this.onload();}},
 api:async(path,data)=>{calls.push(data);if(data.action==='status')return {ready:nativeReady,note:'Use system dictation.',capture:'browser',backend:'hermes',provider:'local',model:'cached',label:'Hermes',cost_note:'Existing model'};if(data.action==='transcribe'){if(transcribeGate)await transcribeGate;return {text:'Native transcript'};}return {};}
};
vm.createContext(context);vm.runInContext(source.slice(source.indexOf('let dictation=null;'),source.indexOf('function usefulFile(f)')),context);
const run=code=>vm.runInContext(code,context);
(async()=>{
 await run('dictate()');assert.equal(calls.length,0,'Working browser speech must not need a harness');assert.equal(recognize.processLocally,false);assert.equal(availabilityCalls,0);assert.ok(notices.some(n=>n[0].includes('may be processed online')));recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Spoken words'}],{isFinal:true})]});
 const a=run("finishDictation('send')"),b=run("finishDictation('send')");await Promise.all([a,b]);assert.equal(node('#request').value,'Draft Spoken words');
 node('#request').value='Keep this';await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Discard'}],{isFinal:true})]});await run("finishDictation('cancel')");assert.equal(node('#request').value,'Keep this');
 await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Another chat'}],{isFinal:true})]});scope='two';await run('finishDictation()');assert.equal(node('#request').value,'Keep this');assert.equal(details.length,1,'Transcript lost on navigation');
 // Older browsers can expose webkitSpeechRecognition without on-device APIs.
 class LegacySpeech{start(){recognize=this;queueMicrotask(()=>this.onstart?.());}stop(){this.onend?.();}abort(){this.onend?.();}}
 context.window.SpeechRecognition=undefined;context.window.webkitSpeechRecognition=LegacySpeech;
 const beforeLegacy=calls.length;await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Legacy speech'}],{isFinal:true})]});await run('finishDictation()');assert.equal(calls.length,beforeLegacy);assert.ok(node('#request').value.includes('Legacy speech'));
 node('#request').value='Keep this';
 // Cancelling a pending browser permission request must not wait on that prompt.
 context.window.SpeechRecognition=Speech;context.window.webkitSpeechRecognition=undefined;browserOutcome='pending';const waiting=run('dictate()');await run("finishDictation('cancel')");await waiting;assert.equal(run('dictation'),null);assert.equal(calls.length,beforeLegacy);
 // Denial is final for this attempt; it must not open a native/host microphone.
 browserOutcome='not-allowed';await assert.rejects(run('dictate()'),/Microphone access was denied/);assert.equal(calls.length,beforeLegacy);assert.equal(run('dictation'),null);
 // Preserve recognized words after a connection error, without completing Send.
 browserOutcome='start';await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Recovered words'}],{isFinal:true})]});recognize.onerror({error:'network'});await assert.rejects(run("finishDictation('send')"),/could not connect/);assert.ok(node('#request').value.includes('Recovered words'));assert.equal(calls.length,beforeLegacy);node('#request').value='Keep this';
 // A service that cannot start can use the existing native fallback once.
 browserOutcome='service-not-allowed';node('#request').selectionStart=9;node('#request').selectionEnd=9;await run('dictate()');await run('finishDictation()');assert.equal(calls.filter(r=>r.action==='transcribe').length,1);assert.equal(node('#request').value,'Keep this Native transcript');node('#request').value='Keep this';calls.length=0;
 context.window.SpeechRecognition=undefined;node('#request').selectionStart=9;node('#request').selectionEnd=9;
 await run('dictate()');await Promise.all([run("finishDictation('send')"),run("finishDictation('send')")]);assert.equal(calls.filter(r=>r.action==='transcribe').length,1);assert.equal(node('#request').value,'Keep this Native transcript');assert.ok(stopped>0,'Mic left recording');
 let release;transcribeGate=new Promise(r=>release=r);await run('dictate()');const finish=run("finishDictation('send')");await new Promise(r=>setImmediate(r));const cancel=run("finishDictation('cancel')");release();const result=await finish;await cancel;assert.equal(result.cancelled,true);assert.equal(node('#request').value,'Keep this Native transcript');
 assert.equal(run('dictation'),null);assert.equal(node('#dictation-cancel').hidden,true);assert.equal(installCalls,0);assert.equal(availabilityCalls,0);
 context.navigator.mediaDevices.getUserMedia=async()=>{throw Error('Permission denied');};await assert.rejects(run('dictate()'),/Permission denied/);assert.equal(run('dictation'),null);
 nativeReady=false;await assert.rejects(run('dictate()'),/Use system dictation/);assert.equal(run('dictation'),null);
 console.log('Dictation UI passed: browser speech without local models or harnesses, legacy browser APIs, online disclosure, no downloads, native fallback, Stop/Send/Cancel, permission denial, pending-permission cancellation, partial transcripts and microphone cleanup.');
})().catch(e=>{console.error(e);process.exitCode=1;});
