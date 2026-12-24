// Shared by both static development formats. Pending operations are private
// to the tab; serialize durable writes and merge only what the writer changed.
function bankIdentity(text, kind="word") {
  return (kind==="line" ? "line:" + text : "word:" + String(text).toLowerCase());
}
function createWordBank(key, changed) {
  const pending = [], journalKey=key+":pending-v1";
  let durable = [], readable = false, inFlight = null, lastFault, journalOK=true, restoreFault=false;
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const identity = item => bankIdentity(item.text,item.kind);
  const locate = (items,id) => items.findIndex(x=>identity(x)===id);
  function fault(reason,error) {
    if (lastFault !== reason) window.deviceHealth?.log("Word bank "+reason,error);
    lastFault=reason;
  }
  // A lock request is asynchronous. Journal the edit synchronously before
  // showing it, so an immediate reload/route change cannot erase it.
  const validItem=item=>item!=null&&typeof item.text==="string"&&item.text.trim()&&item.text.length<=10000;
  const validItems=items=>Array.isArray(items)&&items.every(validItem);
  function validOperation(op) {
    if(!op||typeof op.known!=="boolean")return false;
    if(op.type==="replace")return validItems(op.base)&&validItems(op.next);
    return op.type==="item"&&typeof op.id==="string"&&[op.base,op.next].every(item=>
      item===undefined||(validItem(item)&&identity(item)===op.id));
  }
  function persistPending() {
    try {
      if(pending.length)sessionStorage.setItem(journalKey,JSON.stringify(pending));
      else sessionStorage.removeItem(journalKey);
      journalOK=true;return true;
    }catch(e){journalOK=false;fault("reload recovery",e);return false;}
  }
  try {
    const raw=sessionStorage.getItem(journalKey);
    if(raw!==null){
      const ops=JSON.parse(raw);
      if(!Array.isArray(ops)||!ops.every(validOperation))throw new TypeError("Invalid pending word-bank edits");
      pending.push(...ops);
    }
  }catch(e){restoreFault=true;journalOK=false;fault("reload recovery",e);}
  function unsavedMessage(message){
    return message+(journalOK?"":" Reload recovery is unavailable; download unsaved edits before leaving.");
  }
  function read() {
    let raw;
    try { raw=localStorage.getItem(key); }
    catch(e) { readable=false; fault("read",e);return false; }
    try {
      const value=JSON.parse(raw??"[]");
      if (!Array.isArray(value)||value.some(item=>typeof item?.text!=="string"||!item.text.trim()||item.text.length>10000))
        throw new TypeError("Invalid word bank");
      durable=value;readable=true;return true;
    } catch(e) { readable=false;fault("parse",e);return false; }
  }
  function apply(items, op) {
    if(op.type==="replace")return op.next.slice();
    const next=items.slice(), i=locate(next,op.id);
    if(op.next===undefined) {if(i>=0)next.splice(i,1);}
    else if(i>=0)next[i]=op.next;
    else next.unshift(op.next);
    return next;
  }
  function overlay() {return pending.reduce(apply,durable.slice());}
  function snapshot() {read();return overlay();}
  function match(items,op) {
    if(op.type==="replace")return op.known&&same(items,op.base);
    const current=items[locate(items,op.id)];
    // Retrying an edit with no readable base may create an absent item but
    // cannot erase a previously unseen durable item.
    return op.known ? same(current,op.base) : current===undefined&&op.next!==undefined;
  }
  function equalTarget(items,op) {
    return op.type==="replace" ? same(items,op.next) : same(items[locate(items,op.id)],op.next);
  }
  function drop(op) {const i=pending.indexOf(op);if(i>=0){pending.splice(i,1);persistPending();}}
  async function flush() {
    if(!pending.length)return true;
    if(inFlight)return inFlight;
    const run=async()=>{
      if(!navigator.locks?.request) {
        changed(unsavedMessage("Safe cross-tab word-bank saving is unavailable. Edits are in this tab only."));
        return false;
      }
      const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),5000);
      let conflict=false;
      try {
        await navigator.locks.request("word-bank-edit:"+key,{mode:"exclusive",signal:controller.signal},()=>{
          for(const op of pending.slice()){
            if(!read())break;
            if(equalTarget(durable,op)) {drop(op);continue;}
            if(!match(durable,op)){conflict=true;continue;}
            const next=apply(durable,op);
            try{
              localStorage.setItem(key,JSON.stringify(next));
              durable=next;drop(op);lastFault=undefined;
            }catch(e){fault("write",e);break;}
          }
        });
      }catch(e){fault("lock",e);}
      finally{clearTimeout(timer);}
      changed(pending.length ? unsavedMessage(conflict
        ? "Saved words changed elsewhere. Unresolved edits are in this tab only."
        : "Word bank not fully saved. Edits are in this tab only.")
        : "Word bank saved.");
      return pending.length===0;
    };
    inFlight=run().finally(()=>{inFlight=null;});
    return inFlight;
  }
  function enqueue(op) {
    pending.push(op);
    persistPending();
    changed(unsavedMessage("Saving word bank…"));
    return flush();
  }
  function toggle(text,kind,before) {
    text=String(text??"");kind=kind==="line"?"line":"word";
    if(kind!=="line")text=text.trim();
    if(!text.trim())return Promise.resolve(false);
    if(text.length>10000){
      changed("This item exceeds the 10,000-character lyric limit. It was not shortened or saved.");
      return Promise.resolve(false);
    }
    const items=snapshot(), known=readable, id=bankIdentity(text,kind),
      base=items[locate(items,id)], next=base?undefined:{text,kind},
      op={type:"item",id,base,next,known};
    before?.(apply(items,op),items);
    return enqueue(op);
  }
  function replace(next,before) {
    const items=snapshot();
    if(!Array.isArray(next)||next.some(x=>typeof x?.text!=="string"||!x.text.trim()||x.text.length>10000)){
      changed("Word bank was not replaced. Invalid or oversized item.");return Promise.resolve(false);
    }
    if(same(items,next)){
      changed(pending.length?"Saving word bank…":"Word bank already saved.");
      return pending.length?flush():Promise.resolve(true);
    }
    const op={type:"replace",base:items,next:next.slice(),known:readable};
    before?.(op.next,items);
    return enqueue(op);
  }
  function discard() {
    if(inFlight||!pending.length)return false;
    pending.length=0;
    persistPending();
    read();changed("Discarded unsaved edits. Saved words were not changed.");
    return true;
  }
  addEventListener("storage",event=>{if(event.key===key||event.key===null)changed();});
  // The caller's state and controls are initialized before callbacks fire.
  queueMicrotask(()=>{
    if(pending.length){changed("Recovering unsaved word-bank edits…");flush();}
    else if(restoreFault)changed("Word-bank reload recovery was unavailable.");
  });

  return {snapshot,toggle,replace,flush,discard,unsaved:()=>pending.length,
    busy:()=>!!inFlight,
    exportEdits:()=>({version:1,bank:snapshot(),pending:pending.map(op=>({...op,delete:op.type==="item"&&op.next===undefined}))})};
}
