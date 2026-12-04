/* Local-only Feishu controls. Every mutation uses the version actually displayed. */
(() => {
  const el=id=>document.getElementById(id), labels={sync:'同步',paused:'暂停',excluded:'排除'};
  const date=n=>n==null?'尚未覆盖':new Date(n).toLocaleString();
  let state=null, preview=null, sequence=0, loaded=false;
  const post=(url,body={})=>request(url,{method:'POST',body:JSON.stringify(body)});
  const action=fn=>async()=>{try{await fn();await refreshFeishu();}catch(e){notice(e.message+'；请刷新后重新核对，不会自动重提。',true)}};
  function invalidate(){sequence++;preview=null;el('fi-confirm').disabled=true;el('fi-preview-text').textContent='';}
  function renderPolicies(){
    if(!state)return;
    const query=el('fi-filter').value.toLocaleLowerCase(), filter=el('fi-state-filter').value;
    const selected=state.sources.filter(s=>(!filter||s.state===filter)&&(!el('fi-kind-filter').value||state.detail.sources.find(r=>r.id===s.source_id)?.kind===el('fi-kind-filter').value)&&(!el('fi-error-filter').value||Boolean(state.detail.sources.find(r=>r.id===s.source_id)?.error)===(el('fi-error-filter').value==='error'))&&(`${s.name} ${s.source_id}`).toLocaleLowerCase().includes(query));
    el('fi-policies').replaceChildren();
    for(const s of selected){
      const box=document.createElement('div');box.className='result';
      const source=state.detail.sources.find(r=>r.id===s.source_id)||{};
      const info=document.createElement('p');info.textContent=`${s.name} · ${source.kind||''} · ${labels[s.state]}${s.needs_confirmation?'（旧停止状态待确认）':''} · 来源 ${s.source_id}`;box.append(info);
      const coverage=document.createElement('p');coverage.textContent=`主消息覆盖：${date(s.main_upper_ms)}；最近增量：${s.last_incremental||'尚未完成'}；历史完整核对：${date(s.last_full_upper_ms)}；话题已知 ${s.threads.known_threads}，尚无基线 ${s.threads.unchecked_threads}，到期 ${s.threads.due_threads}，已知巡检逾期 ${s.threads.overdue_seconds||0} 秒，最早巡检 ${date(s.threads.oldest_checked_at==null?null:s.threads.oldest_checked_at*1000)}。本地整理与上述云端覆盖分别显示。`;box.append(coverage);
      const stage=document.createElement('p');stage.textContent=`阶段 ${source.phase||'等待'}；已保存 ${source.messages||0}，可检索 ${source.searchable_messages||0}；${source.error?feishuErrorText(source.error):'无当前来源错误'}`;box.append(stage);
      for(const target of Object.keys(labels)){
        const b=document.createElement('button');b.className='secondary';b.textContent=`设为${labels[target]}`;b.disabled=target===s.state;
        b.onclick=action(async()=>{
          if(target==='excluded'&&!window.confirm('排除后该会话专属历史退出检索和原文读取；本机副本保留。确认排除？'))return;
          if(s.state==='excluded'&&!window.confirm(`恢复将给尚存缓存新的读取资格，旧引用仍失效。${target==='paused'?'保持暂停，不发起拉取。':'允许后续消息获取，自动开启时会进入后续轮次。'}确认恢复？`))return;
          b.disabled=true;info.textContent+=' · 正在保存并取消旧获取';
          await request('/api/feishu/policy/'+encodeURIComponent(s.source_id),{method:'PATCH',body:JSON.stringify({state:target,expected_revision:s.revision_token})});
          notice('策略已持久保存，旧代次禁止提交；在途读取正在取消，最迟60秒收尾。');
        });box.append(b);
      }
      el('fi-policies').append(box);
    }
    if(!selected.length)el('fi-policies').textContent='没有符合筛选的已选来源。';
  }
  window.addEventListener('smm-feishu-state',e=>{
    const d=e.detail, a=d.auto;state={...a,detail:d};window.feishuSyncRevision=a.revision_token;
    if(!loaded){el('fi-interval').value=a.interval_seconds;el('fi-thread').value=a.thread_check_seconds;el('fi-space').value=a.min_free_mib;loaded=true;}
    el('fi-state').textContent=`自动更新：${a.enabled?'开启':'关闭'}；当前 ${{off:'关闭',running:'运行',stopping:'正在停止',waiting:'等待下次计划',waiting_for_user:'等待处理（须明确重试）',space:'空间不足，等待明确继续',authorization:'授权阻塞',identity:'账号不符',dependency:'依赖不可用',internal:'后台错误，等待处理'}[a.state]||a.state}；阻塞原因 ${a.blocked||'无'}；可用 ${a.free_mib} MiB；下次计划 ${date(a.next_due? a.next_due*1000:null)}；当前消息任务 ${a.tasks.length}；等待处理来源 ${(a.waiting_sources||[]).length}。${a.worker_error?'工作器错误：'+JSON.stringify(a.worker_error):''}`;
    const auth=d.auth;el('fi-auth').textContent=`绑定 ${d.account?.user_name||'尚未接入'}；授权 ${auth.state}；官方CLI ${d.account?.cli_version||'待配置'}；最近核验 ${date(auth.last_checked_at?auth.last_checked_at*1000:null)}；缺少权限 ${auth.missing_scopes?.join('、')||(auth.missing_scopes===null?'旧权限未知，请在原profile检查':'无')}。核验成功后仍须明确继续。引用位置：${d.cli_reference?JSON.stringify(d.cli_reference):'请在终端配置'}`;
    for(const id of ['fi-start','fi-stop','fi-retry','fi-full','fi-disconnect','fi-preview'])el(id).disabled=!d.configured;
    renderPolicies();
  });
  el('fi-filter').oninput=renderPolicies;el('fi-state-filter').onchange=renderPolicies;el('fi-kind-filter').onchange=renderPolicies;el('fi-error-filter').onchange=renderPolicies;
  el('fi-copy-auth').onclick=action(async()=>{if(!state?.detail.configured)throw Error('首次接入请查看终端auth authorize --help，并明确指定原CLI路径与profile');const quote=s=>"'"+String(s).replaceAll("'","'\"'\"'")+"'";await navigator.clipboard.writeText('smm --db '+quote(state.detail.archive_path)+' feishu auth authorize --expected-binding-revision '+quote(state.detail.auth.binding_revision_token));notice('已复制当前档案已有绑定的授权命令；在本机终端核对后运行。');});
  el('fi-start').onclick=action(async()=>{if(!state)return;await post('/api/feishu/auto/start',{expected_revision:state.revision_token,interval_seconds:Number(el('fi-interval').value),thread_check_seconds:Number(el('fi-thread').value),min_free_mib:Number(el('fi-space').value)});notice('自动设置已保存，请核对当前状态、任务和真实覆盖。');});
  el('fi-stop').onclick=action(async()=>{await post('/api/feishu/auto/stop');notice('已持久关闭自动更新，正在取消当前账号全部消息获取，最迟60秒收尾。');});
  el('fi-retry').onclick=action(async()=>{const r=await post('/api/feishu/sync',{retry_failed:true,expected_revision:state.revision_token});notice(r.status==='no_work'?'没有仍获准的失败来源。':'已提交失败来源重试，请查看任务实际终态。');});
  el('fi-full').onclick=action(async()=>{if(!window.confirm('全量核验会重新读取允许来源的全部可见历史，可能耗时较长并增加磁盘占用。确认执行？'))return;const r=await post('/api/feishu/sync',{full:true,expected_revision:state.revision_token});notice(r.status==='no_work'?'没有获准来源。':'已提交全量核验，请查看任务终态。');});
  el('fi-disconnect').onclick=action(async()=>{if(!window.confirm('仅断开SMM并停止本账号获取，保留缓存和私有策略，不退出共享CLI。确认？'))return;await post('/api/feishu/auth/disconnect',{expected_binding_revision:state.detail.auth.binding_revision_token});invalidate();loaded=false;notice('SMM已断开，共享CLI登录保留。');});
  const download=async(url,name)=>{const response=await fetch(url,{cache:'no-store'});if(!response.ok)throw Error('导出失败');const blob=await response.blob(),urlObject=URL.createObjectURL(blob),a=document.createElement('a');a.href=urlObject;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(urlObject),1000);};
  el('fi-export').onclick=action(()=>download('/api/feishu/policy/export','smm-feishu-private-policy.json'));
  for(const id of ['fi-import','fi-excluded','fi-paused'])el(id).onchange=invalidate;
  el('fi-preview').onclick=action(async()=>{
    invalidate();const serial=sequence, files=['fi-import','fi-excluded','fi-paused'].map(id=>el(id).files[0]);
    const body={binding_revision_token:state.detail.auth.binding_revision_token};
    if(files[0]){if(files[1]||files[2])throw Error('规范文件与旧清单不能混用');body.payload=JSON.parse(await files[0].text());}
    else{if(!files[1]||!files[2])throw Error('请选择规范文件，或同时选择两份旧清单');body.excluded=JSON.parse(await files[1].text());body.paused=JSON.parse(await files[2].text());}
    const result=await post('/api/feishu/policy/import/preview',body);if(sequence!==serial)return;
    preview={token:result.preview_token,serial,files,contents:await Promise.all(files.map(f=>f?f.text():null))};
    el('fi-preview-text').textContent=JSON.stringify(result.changes,null,2);el('fi-confirm').disabled=false;
  });
  el('fi-confirm').onclick=action(async()=>{
    const p=preview;if(!p||p.serial!==sequence)throw Error('文件选择已变化，请重新预览');
    const now=await Promise.all(p.files.map(f=>f?f.text():null));if(now.some((s,i)=>s!==p.contents[i])){invalidate();throw Error('文件已变化，请重新预览');}
    const token=p.token;invalidate();await post('/api/feishu/policy/import/confirm',{preview_token:token});notice('已应用刚查看的策略；未发起拉取或物理删除。');
  });
  el('fi-errors-refresh').onclick=action(async()=>{
    const params=new URLSearchParams({unresolved:String(el('fi-unresolved').checked)});
    if(el('fi-error-source').value)params.set('source_id',el('fi-error-source').value);
    if(el('fi-error-task').value)params.set('task_id',el('fi-error-task').value);
    const rows=await request('/api/feishu/errors?'+params);el('fi-errors').replaceChildren();
    for(const row of rows){const b=document.createElement('button');b.className='secondary';b.textContent=`${row.code} · ${row.phase} · ${row.resolved?'已恢复':'未解决'} · ${row.error_id}`;b.onclick=action(async()=>{el('fi-error-detail').textContent=JSON.stringify(await request('/api/feishu/errors/'+encodeURIComponent(row.error_id)),null,2);});el('fi-errors').append(b);}
    if(!rows.length)el('fi-errors').textContent='没有符合筛选的错误。';
  });
  el('fi-errors-export').onclick=action(()=>download('/api/feishu/errors/export','smm-feishu-diagnostics.json'));
})();
