// Only translate interface copy. Stored titles, IDs, subscribed files and
// the event labels already published to the system calendar stay unchanged.
const enText={
 '本机 Agent':'Local agent','重新连接':'Reconnect','断开':'Disconnect',
 '本机目录读写已验证':'Local read/write verified','正在检查本机目录':'Checking local folder',
 '本机 Agent 已断开':'Local agent disconnected','检查桌面插件的 Node.js 授权':'Check desktop Node.js permission',
 '目录检查失败':'Local folder check failed','请先用 Skill 初始化专用目录':'Run bridge init first',
 '日历与回顾':'Calendar & History','日历':'Calendar','月历':'Month','当日明细':'Day details','上月':'Previous month','下月':'Next month','今天':'Today','选择日期':'Choose date','显示内容':'Show categories',
 '一':'Mon','二':'Tue','三':'Wed','四':'Thu','五':'Fri','六':'Sat','日':'Sun',
 '同步与设置':'Sync & settings','SP 同步':'SP sync','正在读取…':'Loading…','同步':'Sync','手机日历':'Phone calendar','手机日历设置':'Phone calendar settings','设置':'Settings','备份记录':'Back up history','恢复记录':'Restore history',
 '补记':'Log time','补记一段时间':'Log time','修改时段':'Edit entry','关闭':'Close','事项':'Activity','做了什么？':'What did you work on?','开始时间':'Start','结束时间':'End','记录随 SP 同步，不改动任务状态或原生工时':'Entries sync through SP. Task status and tracked totals stay unchanged.',
 '删除记录':'Delete','确认删除这段？':'Confirm delete','保存记录':'Save entry',
 '以下内容用于手机系统日历。Android 版 SP 也可直接在手机上更新文件':'Choose what appears in your phone calendar. You can also publish directly from SP on Android.',
 '启用后，手机收到 SP 同步时自动更新本机文件，无需电脑在线':'Update a local calendar file when SP syncs. Your computer can be offline.',
 '首次写入后，在 ICSx⁵ 点「＋ → 选择文件」订阅上面的文件。已订阅电脑导出的 SP 日历时，只保留一份可见':'In ICSx⁵, tap + and choose this file. Hide any duplicate SP subscriptions.',
 '未完成的计划':'Scheduled tasks','完成日':'Completions','计时与补记':'Time entries',
 '选一台电脑导出 SP-日历.ics，文件夹需另行同步至手机。安卓端用 ICSx⁵ 订阅该文件。在另一台电脑选择目录会转移导出权限':'Choose a folder synced to your phone and subscribe to the file in ICSx⁵. Choosing a new computer transfers publishing to it.',
 '文件含所选类别的标题、项目名与时间。无预估的定时计划暂占 30 分钟':'Includes titles, projects and times. Timed plans without an estimate use 30 minutes.',
 '下载一次':'Download','选择日历文件':'Choose file','停用自动更新':'Stop updates','立即更新':'Update now',
 '计划':'Planned','完成':'Done','计时':'Timer','用时':'Time','工作时段':'Sessions','工时汇总':'Totals','完成记录':'Completed tasks','SP 每日工时 · 单独汇总':'Daily totals from SP',
 '该日记录已被上方筛选隐藏':'Your filters hide all entries for this day.','当天没有已排期的任务':'No tasks scheduled','当天暂无记录':'No entries for this day',
 '前日 ':'Prev. day ','跨日 ':'Next day ','暂占 30 分钟':'Estimated 30 min','计时中断，请核对':'Timer interrupted. Check this entry.','合计':'Total','全天':'All day',
 '请填入事项和已过去的有效时段，单段最长 31 天':'Add an activity and a past time range of up to 31 days.',
 '启用本机更新':'Enable on this phone','请用 Android 版 SP 开启本机更新。网页版可查看记录或手动下载文件':'Use SP for Android for automatic updates. You can still view and download on the web.',
 '当前 SP 未提供 Android 文件接口，可手动下载或用电脑导出':'File access unavailable. Download a copy or export on your computer.',
 '本机自动更新不可用':'Local updates unavailable','尚未启用手机日历':'Not set up','正在更新本机日历…':'Updating local calendar…','日历导出设备 · ':'Publishing from · ','本机':'This device','另一台设备':'Another device','其他设备':'Other device',
 '还没有设备负责导出文件':'No computer selected','重新选择目录':'Change folder','选择同步目录':'Choose folder','等待写入 ':'Waiting to update ','由另一台设备更新 ICS':'Published by another device','尚未绑定日历文件':'No file selected',' · 自动写文件请在电脑 Edge 或 Chrome 设置':' · Use Edge or Chrome on a computer for automatic updates',
 '本机更新已停用，已保留原文件':'Updates stopped. Existing file kept.','自动更新已停用，保留原文件':'Updates stopped. Existing file kept.',
 '其他设备已接管日历导出':'Another device now publishes the calendar.','请重新选择目录并授权':'Select the folder and grant access again.','正在更新…':'Updating…','至少选择一种内容':'Select at least one category.','文件过大':'File too large.',
 '请选择本插件导出的有效 JSON 记录':'Choose a valid JSON backup from this plugin.','正在请求 SP 同步…':'Requesting sync…','已请求同步 · 传输结果请看 SP 同步状态':'Sync requested. Check the SP sync indicator.','同步请求未完成':'Sync request failed','SP 读取失败':'Could not read SP data',
 '无法保存本地记录':'Could not save to this device.','手机日历内容无法读取':'Could not read the calendar.','日历文件位置已被占用':'Calendar path is already in use.','手机日历回读不一致':'Could not verify the saved calendar.',
 '当前 SP 无法使用 Android 文件接口':'Android file access unavailable.','请先选择 .ics 文件':'Select an .ics file first.','需要重新授权日历文件':'Grant calendar file access again.','日历回读不一致，请检查文件同步':'Could not verify the saved calendar. Check file sync.',
 '此版本缺少 SP 同步接口，请升级到 20.4.0 或更高版本':'Update Super Productivity to 20.4.0 or later.','SP 历史格式异常，已暂停日历导出':'Invalid history data. Calendar export paused.','SP 回读与刚保存的值不同，请刷新后核对':'The saved value has changed. Refresh to check.',
 '时段格式异常，请检查记录或备份文件':'Invalid time entry. Check your backup.','SP 历史编号异常，已暂停导出':'Invalid history ID. Export paused.','SP 暂时无法列出历史记录':'History is temporarily unavailable.','正在接收 SP 数据，请稍后刷新':'SP is receiving data. Refresh shortly.',
 '记录已在其他窗口或设备改变，请关闭后重新打开':'Another window or device changed this entry. Reopen it.','记录编号无效':'Invalid entry ID.','请使用 SP 主界面的同步按钮':'Use the main SP sync button.',
 '应用数据暂不可用':'App data unavailable.','目标文件含其他内容，请新建空白 ICS 文件':'Choose an empty ICS file. This file belongs to another calendar.','日历编号重复，未导出':'Duplicate calendar ID. Export skipped.',
 '本机日历更新失败':'Local calendar update failed','无法绑定':'Could not connect','旧版记录迁入未完成，点「同步」重试':'Migration incomplete. Tap Sync to retry.'
};
let english=false;
const t=zh=>english?(enText[zh]??zh):zh;
const trError=e=>String(e?.message||e).split(' · ').map(t).join(' · ');
function useLanguage(code){
 const lang=String(code||navigator.language||'en').toLowerCase();
 english=!/^zh($|[-_])/.test(lang);
 document.documentElement.lang=english?'en':'zh-CN';
}
async function initialLanguage(){
 try{useLanguage(await window.PluginAPI.getCurrentLanguage?.()||window.PluginAPI.cfg?.lang?.code);}
 catch{useLanguage();}
}
function captureUI(){
 const strings=[];
 const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
 for(let n=walker.nextNode();n;n=walker.nextNode()){
   if(n.parentElement.closest('script,style'))continue;
   const zh=n.nodeValue.trim();
   if(Object.hasOwn(enText,zh))strings.push(()=>{n.nodeValue=t(zh);});
 }
 for(const key of ['placeholder','aria-label','title'])for(const el of document.querySelectorAll('['+key+']')){
   const zh=el.getAttribute(key);
   if(Object.hasOwn(enText,zh))strings.push(()=>el.setAttribute(key,t(zh)));
 }
 return ()=>{document.title=t('日历与回顾');for(const translate of strings)translate();};
}
function durationLabel(ms){
 if(!english)return elapsed(ms);
 if(ms<60000)return Math.max(1,Math.round(ms/1000))+'s';
 const min=Math.round(ms/60000);
 return [Math.floor(min/60)?Math.floor(min/60)+'h':'',min%60?min%60+'m':''].filter(Boolean).join(' ');
}
