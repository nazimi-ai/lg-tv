const fs = require('fs');
const path = require('path');
const { Client } = require('./sdk/node_modules/ssh2');
const devices = JSON.parse(fs.readFileSync('work/cli-state/.webos/tv/novacom-devices.json'));
const tv = devices.find(d => d.name === 'ridgeline-g1');
const latest = 'outputs/tv-baseline/latest';
const baseline = process.env.TV_BASELINE_DIR || (fs.existsSync(latest) ? latest : 'outputs/tv-baseline');
const apps = JSON.parse(fs.readFileSync(path.join(baseline, 'apps.json')));
const ids = ['netflix','com.wbd.stream','com.apple.appletv','amazon','hulu','com.webos.app.livetv','com.webos.app.lgchannels'];
const ssh = new Client();
ssh.on('error', e=>{console.error(e.message);process.exitCode=1;});
ssh.on('ready',()=>ssh.sftp(async (err,sftp)=>{
 try {
  if(err) throw err;
  fs.mkdirSync('work/tile-art',{recursive:true});
  for(const id of ['com.webos.app.livetv']){
   const a=apps.find(x=>x.id===id);
   const from=path.posix.join(a.folderPath,a.largeIcon);
   const data=await new Promise((ok,fail)=>sftp.readFile(from,(e,d)=>e?fail(e):ok(d)));
   fs.writeFileSync('work/tile-art/'+id+'.png',data);
   console.log(id,data.length);
  }
 }catch(e){console.error(e.message);process.exitCode=1;}finally{ssh.end();}
})).connect({host:tv.host,port:9922,username:'prisoner',privateKey:fs.readFileSync(path.join('work/cli-state/ssh-keys',tv.privateKey.openSsh)),passphrase:tv.passphrase,readyTimeout:8000});
