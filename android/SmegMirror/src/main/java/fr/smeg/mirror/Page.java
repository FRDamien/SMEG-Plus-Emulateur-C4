package fr.smeg.mirror;

/**
 * Page HTML servie sur « / ». Écrite pour un vieux QtWebKit (2010-2012) : HTML 4.01, CSS 2.1,
 * JavaScript ES3 uniquement (var, function, pas de const/let/=>/flexbox/XHR), fond noir.
 *
 *  - mode "mjpeg" : <img src="/stream.mjpg">.
 *  - mode "auto"  : comme mjpeg, mais si au bout de 6 s l'image n'a aucune taille (navigateur qui
 *                   ne sait pas lire le MJPEG), bascule sur "/?mode=jpeg".
 *  - mode "jpeg"  : deux <img> en alternance qui rechargent /snapshot.jpg?wait=1 (pas de clignotement).
 *
 * Dans les trois modes : contrôle tactile. mousedown/mouseup sur l'image -> /input?t=tap ou
 * t=swipe (coordonnées dans le repère de l'image 800x480), envoyé par new Image().src ;
 * repli onclick si mousedown/mouseup n'arrivent pas ; 3 boutons Retour / Accueil / Récents
 * dans la bande noire du bas.
 */
final class Page {
    private Page() {}

    static String html(String mode, int fps, boolean buttons) {
        boolean jpeg = "jpeg".equals(mode);
        boolean auto = "auto".equals(mode);
        int period = 1000 / Math.max(1, fps);
        StringBuilder s = new StringBuilder(8192);
        s.append("<!DOCTYPE HTML PUBLIC \"-//W3C//DTD HTML 4.01//EN\">\n")
         .append("<html><head>\n")
         .append("<meta http-equiv=\"Content-Type\" content=\"text/html; charset=utf-8\">\n")
         .append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n")
         .append("<title>SmegMirror</title>\n")
         .append("<style type=\"text/css\">\n")
         .append("html,body{margin:0;padding:0;width:100%;height:100%;background:#000;overflow:hidden}\n")
         .append("table{width:100%;height:100%;border:0;border-collapse:collapse}\n")
         .append("td{padding:0;margin:0;text-align:center;vertical-align:middle}\n")
         .append("img{border:0;max-width:100%;max-height:100%}\n")
         .append("#bar{position:absolute;left:0;top:424px;width:800px;height:52px;text-align:center}\n")
         .append(".btn{display:inline-block;width:150px;height:44px;line-height:44px;margin:4px 24px;")
         .append("background:#181818;color:#bbb;border:1px solid #444;font:22px sans-serif;")
         .append("text-decoration:none;-webkit-user-select:none}\n")
         .append("</style></head>\n")
         .append("<body><table cellspacing=\"0\" cellpadding=\"0\"><tr><td>");
        if (jpeg) {
            s.append("<img id=\"a\" src=\"/snapshot.jpg?n=0\" alt=\"\">")
             .append("<img id=\"b\" src=\"\" alt=\"\" style=\"display:none\">");
        } else {
            s.append("<img id=\"a\" src=\"/stream.mjpg\" alt=\"\">");
        }
        s.append("</td></tr></table>\n")
         // 3 gros boutons dans la bande noire du BAS (téléphone en paysage : bandes de 60 px).
         .append(buttons ? "<div id=\"bar\"><a class=\"btn\" id=\"kb\" href=\"#\">◁ Retour</a>"
                 + "<a class=\"btn\" id=\"kh\" href=\"#\">○ Accueil</a>"
                 + "<a class=\"btn\" id=\"kr\" href=\"#\">▭ Récents</a></div>\n" : "")
         .append("<script type=\"text/javascript\">\n")
         // Ajuste l'image à la fenêtre en gardant le ratio (utile sur PC ; sur l'autoradio 800x480
         // l'image a déjà la bonne taille).
         .append("function winW(){return window.innerWidth||document.documentElement.clientWidth||800;}\n")
         .append("function winH(){return window.innerHeight||document.documentElement.clientHeight||480;}\n")
         .append("function fit(im){\n")
         .append(" var w=im.naturalWidth,h=im.naturalHeight;\n")
         .append(" if(!w||!h){return;}\n")
         .append(" var s=Math.min(winW()/w,winH()/h);\n")
         .append(" im.style.width=Math.floor(w*s)+'px';im.style.height=Math.floor(h*s)+'px';\n")
         .append(" im.style.maxWidth='none';im.style.maxHeight='none';\n")
         .append(" placeBar();\n")
         .append("}\n");
        if (jpeg) {
            s.append("var imgs=[document.getElementById('a'),document.getElementById('b')];\n")
             .append("var cur=0,n=0,watchdog=null,PERIOD=").append(period).append(";\n")
             .append("function vis(){return imgs[cur];}\n")
             .append("function arm(ms){if(watchdog){clearTimeout(watchdog);}watchdog=setTimeout(next,ms);}\n")
             .append("function next(){\n")
             .append(" var o=imgs[1-cur];\n")
             .append(" o.onload=function(){\n")
             .append("  var old=imgs[cur];fit(o);o.style.display='inline';old.style.display='none';\n")
             .append("  old.onload=null;old.onerror=null;cur=1-cur;arm(PERIOD);\n")
             .append(" };\n")
             .append(" o.onerror=function(){arm(1000);};\n")
             .append(" n=n+1;o.src='/snapshot.jpg?wait=1&n='+n;\n")
             .append(" arm(15000);\n")   // chien de garde : ni onload ni onerror
             .append("}\n")
             .append("imgs[0].onload=function(){fit(imgs[0]);arm(PERIOD);};\n")
             .append("imgs[0].onerror=function(){arm(1000);};\n")
             .append("arm(3000);\n")
             .append("window.onresize=function(){fit(imgs[cur]);};\n");
        } else {
            s.append("var a=document.getElementById('a');\n")
             .append("function vis(){return a;}\n")
             .append("a.onload=function(){fit(a);};\n")
             .append("setInterval(function(){fit(a);},1000);\n")   // rotation du téléphone
             .append("window.onresize=function(){fit(a);};\n");
            if (auto) {
                s.append("setTimeout(function(){\n")
                 .append(" var w=(typeof a.naturalWidth=='number')?a.naturalWidth:a.width;\n")
                 .append(" if(!w){window.location.replace('/?mode=jpeg');}\n")
                 .append("},6000);\n");
            }
        }
        touchScript(s);
        s.append("</script>\n</body></html>\n");
        return s.toString();
    }

    /** Contrôle tactile, ES3. Les fonctions vis() (image visible) et fit() existent déjà. */
    private static void touchScript(StringBuilder s) {
        s.append("var IW=").append(Coords.IMG_W).append(",IH=").append(Coords.IMG_H).append(";\n")
         .append("var cnt=0,downX=-1,downY=-1,downT=0,lastMouseT=0,lastBtnT=0;\n")
         .append("function now(){return new Date().getTime();}\n")
         .append("function send(q){cnt=cnt+1;var i=new Image();i.src='/input?'+q+'&n='+cnt;}\n")
         // Position absolue de l'image (offsetLeft/offsetTop remontés le long des offsetParent).
         .append("function box(){\n")
         .append(" var im=vis(),l=0,t=0,o=im;\n")
         .append(" while(o){l+=o.offsetLeft;t+=o.offsetTop;o=o.offsetParent;}\n")
         .append(" return [l,t,im.offsetWidth||IW,im.offsetHeight||IH];\n")
         .append("}\n")
         // Barre de boutons en bas de l'image (y = 424 sur l'écran 800x480 du SMEG).
         .append("function placeBar(){\n")
         .append(" var b=document.getElementById('bar');if(!b){return;}\n")
         .append(" var r=box();if(r[3]<100){return;}\n")
         .append(" b.style.left=r[0]+'px';b.style.width=r[2]+'px';b.style.top=(r[1]+r[3]-56)+'px';\n")
         .append("}\n")
         // Coordonnées de l'événement dans le repère de l'image 800x480 (conversion si l'image est
         // affichée à une autre taille).
         .append("function pos(e){\n")
         .append(" var px,py;\n")
         .append(" if(typeof e.pageX=='number'){px=e.pageX;py=e.pageY;}\n")
         .append(" else{px=e.clientX+(document.body.scrollLeft||0);py=e.clientY+(document.body.scrollTop||0);}\n")
         .append(" var r=box();\n")
         .append(" return [Math.round((px-r[0])*IW/r[2]),Math.round((py-r[1])*IH/r[3])];\n")
         .append("}\n")
         .append("function onBar(e){\n")
         .append(" var t=e.target||e.srcElement;\n")
         .append(" while(t){if(t.id=='bar'){return true;}t=t.parentNode;}\n")
         .append(" return false;\n")
         .append("}\n")
         .append("document.onmousedown=function(e){\n")
         .append(" e=e||window.event;if(onBar(e)){return true;}\n")
         .append(" var p=pos(e);downX=p[0];downY=p[1];downT=now();return false;\n")
         .append("};\n")
         .append("document.onmouseup=function(e){\n")
         .append(" e=e||window.event;if(onBar(e)||downX<0){return true;}\n")
         .append(" var p=pos(e),dx=p[0]-downX,dy=p[1]-downY,ms=now()-downT;\n")
         .append(" if(dx*dx+dy*dy<144){send('t=tap&x='+downX+'&y='+downY);}\n")
         .append(" else{ms=Math.max(100,Math.min(800,ms));\n")
         .append("  send('t=swipe&x='+downX+'&y='+downY+'&x2='+p[0]+'&y2='+p[1]+'&ms='+ms);}\n")
         .append(" downX=-1;lastMouseT=now();return false;\n")
         .append("};\n")
         // Repli : si seul onclick arrive (pas de mousedown/mouseup), un tap ; jamais les deux.
         .append("document.onclick=function(e){\n")
         .append(" e=e||window.event;if(onBar(e)){return false;}\n")
         .append(" if(now()-lastMouseT<1000){return false;}\n")
         .append(" var p=pos(e);send('t=tap&x='+p[0]+'&y='+p[1]);return false;\n")
         .append("};\n")
         .append("document.ondragstart=function(){return false;};\n")
         .append("document.onselectstart=function(){return false;};\n")
         // Boutons : onmouseup ET onclick, dédoublonnés (600 ms).
         .append("function key(t){if(now()-lastBtnT<600){return false;}lastBtnT=now();send('t='+t);return false;}\n")
         .append("function bind(id,t){var b=document.getElementById(id);if(!b){return;}\n")
         .append(" b.onmouseup=function(){return key(t);};b.onclick=function(){return key(t);};\n")
         .append(" b.onmousedown=function(){return false;};}\n")
         .append("bind('kb','back');bind('kh','home');bind('kr','recents');\n")
         .append("placeBar();\n");
    }
}
