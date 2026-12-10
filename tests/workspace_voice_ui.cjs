/* Microphone lifecycle without recording a user's microphone or installing assets. */
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[2],'utf8');
const nodes=new Map(),calls=[],notices=[],details=[],events={};let recognize,service='browser',transcribeGate=null,stopped=0,scope='one';
function node(id){if(!nodes.has(id))nodes.set(id,{value:'Draft',selectionStart:5,selectionEnd:5,disabled:false,hidden:false,setAttribute(){},dispatchEvent(){},focus(){},after(n){nodes.set('#'+n.id,n);}});return nodes.get(id);}
class Speech{static async available(){return 'available';}static install(){throw Error('Must never download');}start(){recognize=this;}stop(){this.onend();}abort(){this.onend();}}
Speech.prototype.processLocally=false;
class Recorder{static isTypeSupported(){return true;}constructor(stream,options){this.mimeType=options.mimeType;this.state='inactive';}start(){this.state='recording';}stop(){this.state='inactive';this.ondataavailable({data:new Blob(['audio'])});this.onstop();}}
const context={window:{SpeechRecognition:Speech,MediaRecorder:Recorder,addEventListener:(name,fn)=>events[name]=fn},MediaRecorder:Recorder,Blob,Event:class{},
 navigator:{language:'en-US',mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop(){stopped++;}}]})}},location:{hostname:'localhost'},
 document:{createElement:()=>({setAttribute(){}}),addEventListener(){}},$:node,chatScope:()=>scope,esc:v=>v,rememberChatDraft(){},details:(...a)=>details.push(a),notice:(...a)=>notices.push(a),attempt:fn=>Promise.resolve().then(fn),setTimeout,clearTimeout,setInterval,clearInterval,
 state:{data:{workspace:'fixture'}},token:'fixture',fetch:async()=>{},
 FileReader:class{readAsDataURL(){this.result='data:audio/webm;base64,YXVkaW8=';this.onload();}},
 api:async(path,data)=>{calls.push(data);if(data.action==='status')return {ready:true,capture:'browser',backend:'hermes',provider:'local',model:'cached',label:'Hermes',cost_note:'Existing model'};if(data.action==='transcribe'){if(transcribeGate)await transcribeGate;return {text:'Native transcript'};}return {};}
};
vm.createContext(context);vm.runInContext(source.slice(source.indexOf('let dictation=null;'),source.indexOf('function usefulFile(f)')),context);
const run=code=>vm.runInContext(code,context);
(async()=>{
 await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Spoken words'}],{isFinal:true})]});
 const a=run("finishDictation('send')"),b=run("finishDictation('send')");await Promise.all([a,b]);assert.equal(node('#request').value,'Draft Spoken words');
 node('#request').value='Keep this';await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Discard'}],{isFinal:true})]});await run("finishDictation('cancel')");assert.equal(node('#request').value,'Keep this');
 await run('dictate()');recognize.onresult({resultIndex:0,results:[Object.assign([{transcript:'Another chat'}],{isFinal:true})]});scope='two';await run('finishDictation()');assert.equal(node('#request').value,'Keep this');assert.equal(details.length,1,'Transcript lost on navigation');
 context.window.SpeechRecognition=undefined;node('#request').selectionStart=9;node('#request').selectionEnd=9;
 await run('dictate()');await Promise.all([run("finishDictation('send')"),run("finishDictation('send')")]);assert.equal(calls.filter(r=>r.action==='transcribe').length,1);assert.equal(node('#request').value,'Keep this Native transcript');assert.ok(stopped>0,'Mic left recording');
 let release;transcribeGate=new Promise(r=>release=r);await run('dictate()');const finish=run("finishDictation('send')");await new Promise(r=>setImmediate(r));const cancel=run("finishDictation('cancel')");release();const result=await finish;await cancel;assert.equal(result.cancelled,true);assert.equal(node('#request').value,'Keep this Native transcript');
 assert.equal(run('dictation'),null);assert.equal(node('#dictation-cancel').hidden,true);
 context.navigator.mediaDevices.getUserMedia=async()=>{throw Error('Permission denied');};await assert.rejects(run('dictate()'),/Permission denied/);assert.equal(run('dictation'),null);
 console.log('Dictation UI passed: local/browser-native paths, Stop, Send once, Cancel, cancellation during transcription, chat scope, permission failures and microphone cleanup.');
})().catch(e=>{console.error(e);process.exitCode=1;});
