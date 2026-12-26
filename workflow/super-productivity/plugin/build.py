from pathlib import Path
import json,zipfile
base=Path(__file__).resolve().parent
def source(name):
    return (base/'src'/name).read_text(encoding='utf-8').strip()
manifest=source("manifest.json")
shared=source("calendar.js")+'\n'+source('history.js')+'\n'+source("local.js")
node_source=source('desktop.cjs')+'\nreturn await desktopIO(args);'
host='(()=>{\n"use strict";\nconst desktopSource='+json.dumps(node_source)+';\n'+shared+'\n'+source('android.js')+'\n'+source('agent.js')+'\n'+source('host.js')+'\n})();\n'
view=source('view.html').replace('/* @style */',source('view.css')).replace('/* @code */',shared+'\n'+source('locale.js')+'\n'+source("view.js"))
dst=base/'dist'
dst.mkdir(exist_ok=True)
package=dst/('SP-History-Calendar-'+json.loads(manifest)['version']+'.zip')
with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as arc:
    def emit(name, text):
        # Stable archives on Windows and Linux. No paths or timestamps from the build machine.
        entry=zipfile.ZipInfo(name)
        entry.create_system=3
        entry.external_attr=0o100644 << 16
        arc.writestr(entry,text.encode('utf-8'),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    for name,data in [('manifest.json',manifest),('plugin.js',host),('index.html',view)]:
        emit(name,data)
    for lang in json.loads(manifest)['i18n']['languages']:
        en=lang=='en'
        strings={'PLUGIN':{'NAME':'Calendar & History' if en else '日历与回顾','DESCRIPTION':'Desktop history and project management via the local SP-Agent directory.' if en else '桌面版 · 回看计划和完成日，使用本机 SP-Agent 目录操作补记和项目'}}
        emit(f'i18n/{lang}.json',json.dumps(strings,ensure_ascii=False))
print(package,package.stat().st_size)
