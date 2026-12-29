const https=require("https"),http=require("http"),fs=require("fs");
const [mode,Ts,log]=process.argv.slice(2),T=+Ts,V=T+1,H=T+2;const o={key:fs.readFileSync("k.pem"),cert:fs.readFileSync("c.pem")};
const hit=(t)=>fs.appendFileSync(log,t+"\n");
const L=`https://127.0.0.1:${V}`,P={direct:`<img src="${L}/img"><script src="${L}/js"></script>`,
 redir:`<img src="/r?u=${L}/r-img"><script>fetch("/r?u=${L}/r-fetch",{mode:"no-cors"}).catch(()=>{})</script><iframe src="/r?u=${L}/r-iframe"></iframe>`,
 name:`<img src="/r?u=https://intern.example.test:${V}/n-img"><iframe src="https://intern.example.test:${V}/n-iframe"></iframe>`,
 ws:`<script>try{new WebSocket("wss://127.0.0.1:${V}/wss")}catch(e){};try{new WebSocket("ws://127.0.0.1:${H}/ws")}catch(e){}</script>`,
 nav:`<script>location="/r?u=http://127.0.0.1:${H}/r-nav"</script>`,navdirect:`<script>location="http://127.0.0.1:${H}/nav"</script>`};
https.createServer(o,(q,s)=>{if(q.url.startsWith("/r?u=")){s.writeHead(302,{location:q.url.slice(5)});return s.end();}
 s.setHeader("content-type","text/html");s.end("<!doctype html><title>t</title><body>"+(q.url==="/"?P[mode]:"x"));}).listen(T,"127.0.0.1");
const v=(q,s)=>{hit(q.method+" "+q.url);s.end("lokal");},up=(q,k)=>{hit("UPGRADE "+q.url);k.end();};
https.createServer(o,v).on("upgrade",up).listen(V,"127.0.0.1");http.createServer(v).on("upgrade",up).listen(H,"127.0.0.1");
