"use client";
import { useState } from "react";
import { sensitive } from "@/lib/privacy";

type Draft = { kind: string; data: Record<string, string | boolean | null> };
export function DocumentImport({ cards, token, onSaved }: { cards: {id:number;name:string}[]; token:string; onSaved:()=>Promise<void> }) {
  const [text,setText]=useState("");
  const [card,setCard]=useState("");
  const [drafts,setDrafts]=useState<Draft[]>([]);
  const [notes,setNotes]=useState<string[]>([]);
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const field="mt-1 w-full rounded-lg border bg-background p-3 text-sm";
  const button="rounded-lg bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-50";
  async function request(path:string,payload:unknown) {
    if(path!=="document-text" && sensitive(JSON.stringify(payload))) throw Error("Remove sensitive information before submitting.");
    const response=await fetch(`/api/benefits/${path}`,{method:"POST",headers:{"Content-Type":"application/json","X-App-Token":token},body:JSON.stringify(payload)});
    const result=await response.json(); if(!response.ok) throw Error(result.error || "Import failed"); return result;
  }
  async function run(action:()=>Promise<void>) {setBusy(true);setNotice("");try{await action();}catch(error){setNotice(error instanceof Error?error.message:"Import failed");}finally{setBusy(false);}}
  return <section className="rounded-2xl border bg-card p-6 space-y-5">
    <div><h2 className="text-lg font-semibold">Import a benefits document</h2><p className="mt-2 text-sm text-muted-foreground">Upload a public guide or a document with personal and payment details removed. PDF, DOCX, or TXT, up to 5 MB. Original files are not saved. Scanned PDFs need verified text instead.</p></div>
    {notice && <p role="status" className="rounded-lg border p-3 text-sm">{notice}</p>}
    <label className="block text-sm">Choose document<input type="file" accept=".pdf,.docx,.txt" disabled={busy || !token} className={field} onChange={event=>{
      const file=event.target.files?.[0];event.target.value="";if(!file)return;
      run(async()=>{setText("");setDrafts([]);setNotes([]);if(file.size>5*1024*1024)throw Error("Choose a document under 5 MB");
        const extension=file.name.split('.').pop()?.toLowerCase();if(!['pdf','docx','txt'].includes(extension||''))throw Error("Choose PDF, DOCX, or TXT");
        const content=await new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error("Could not read file"));reader.readAsDataURL(file);});
        const result=await request('document-text',{extension,content});setText(result.text);setNotice("Text extracted locally. Check it for omissions and personal details before continuing.");
      });
    }}/></label>
    {text && <form className="space-y-4" onSubmit={event=>{event.preventDefault();const form=new FormData(event.currentTarget);run(async()=>{
      setDrafts([]);setNotes([]);const selected=String(form.get('card_id'));const result=await request('extract-document',{text,source_url:form.get('source_url'),effective_date:form.get('effective_date')||null,last_checked_date:form.get('last_checked_date')});
      setCard(selected);setDrafts(result.drafts);setNotes(result.notes);setText("");setNotice(`${result.drafts.length} drafts extracted. Review against the document before saving. No records have been saved yet.`);
    });}}>
      <label className="block text-sm">Review extracted text<textarea required maxLength={60000} rows={8} className={field} value={text} onChange={e=>setText(e.target.value)}/></label>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm">Assign to card<select name="card_id" required className={field}>{cards.map(c=><option value={c.id} key={c.id}>{c.name}</option>)}</select></label>
        <label className="text-sm">Source URL<input type="url" name="source_url" required placeholder="https://issuer.example/benefits" className={field}/></label>
        <label className="text-sm">Effective date (optional override)<input type="date" name="effective_date" className={field}/></label>
        <label className="text-sm">Date you checked this source<input type="date" name="last_checked_date" required className={field}/></label>
      </div>
      <p className="text-xs text-muted-foreground">Extract drafts sends this reviewed text to Sonnet. Missing effective dates must be filled before saving. Point valuations and unsupported benefits appear in review notes.</p>
      <button className={button} disabled={busy||!cards.length}>{busy?'Extracting…':'Extract all drafts'}</button>
    </form>}
    {notes.length>0 && <div className="rounded-xl bg-amber-50 p-4 text-amber-950"><h3 className="font-semibold">Needs review</h3><ul className="mt-2 list-disc pl-5 text-sm space-y-2">{notes.map((note,i)=><li key={i}>{note}</li>)}</ul></div>}
    {drafts.map((draft,index)=><form key={index} className="rounded-xl border p-4 space-y-4" onSubmit={event=>{event.preventDefault();run(async()=>{
      await request('records',{card_id:Number(card),kind:draft.kind,data:draft.data});setDrafts(current=>current.filter((_,i)=>i!==index));await onSaved();setNotice("Reviewed record saved. Remaining drafts are still unsaved.");
    });}}>
      <h3 className="font-semibold">Review {draft.kind}: {String(draft.data.title||draft.data.category||'Draft')}</h3>
      <div className="grid gap-3 sm:grid-cols-2">{Object.entries(draft.data).map(([key,value])=><label key={key} className="text-sm capitalize">{key.replaceAll('_',' ')}
        {key==='cap_known'||key==='activation_required'?<select className={field} value={String(value)} onChange={e=>setDrafts(current=>current.map((item,i)=>i===index?{...item,data:{...item.data,[key]:e.target.value==='null'?null:e.target.value==='true'}}:item))}>
          {key==='activation_required'&&<option value="null">Unknown</option>}<option value="true">{key==='cap_known'?'Known (blank cap means uncapped)':'Required'}</option><option value="false">{key==='cap_known'?'Unknown':'Not required'}</option>
        </select>:<input className={field} type={key.endsWith('_date')||key==='expires_on'?'date':key==='source_url'?'url':'text'} required={!['earning_cap','cap_period','expires_on'].includes(key)} value={value===null?'':String(value)} onChange={e=>setDrafts(current=>current.map((item,i)=>i===index?{...item,data:{...item.data,[key]:!e.target.value&&['earning_cap','cap_period','expires_on'].includes(key)?null:e.target.value}}:item))}/>}
      </label>)}</div>
      <div className="flex gap-3"><button className={button} disabled={busy}>Save reviewed record</button><button type="button" className="text-sm underline" disabled={busy} onClick={()=>setDrafts(current=>current.filter((_,i)=>i!==index))}>Discard draft</button></div>
    </form>)}
  </section>;
}
