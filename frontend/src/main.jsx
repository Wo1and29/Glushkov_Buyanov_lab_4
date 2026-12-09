import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';
async function api(path,options={}){
 const r=await fetch('/api'+path,options); const d=await r.json();
 if(!r.ok) throw Error(`${r.status}: ${Array.isArray(d.detail)?d.detail.map(x=>x.message).join('; '):d.detail}`); return d;
}
function App(){
 const [mode,setMode]=useState(location.pathname==='/login'?'login':'register'),[login,setLogin]=useState(''),[password,setPassword]=useState(''),[message,setMessage]=useState(''),[error,setError]=useState(false),[session,setSession]=useState(null),[resources,setResources]=useState([]),[results,setResults]=useState({});
 function navigate(m){setMode(m);history.pushState({},'', '/'+m);setMessage('');setError(false);}
 async function submit(e){e.preventDefault();setMessage('');setError(false);try{
 const data=await api('/'+mode,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({login,password})});setPassword('');
 if(mode==='register')setMessage('Пользователь создан. Уровень допуска: '+data.clearance);else {setSession(data);setResources(await api('/resources',{headers:{Authorization:'Bearer '+data.token}}));}
 }catch(e){setError(true);setMessage(e.message)}}
 async function open(r){try{const d=await api('/resources/'+r.id,{headers:{Authorization:'Bearer '+session.token}});setResults(p=>({...p,[r.id]:{text:'200: '+d.content,ok:true}}));}catch(e){setResults(p=>({...p,[r.id]:{text:e.message,ok:false}}));}}
 return <main><header><span>ЛАБОРАТОРНАЯ РАБОТА №4 · ВАРИАНТ 1</span><h1>Мандатная модель доступа</h1><p>Регистрация пользователя и проверка уровня допуска</p></header>{!session?<section><nav><button className={mode==='register'?'active':''} onClick={()=>navigate('register')}>Регистрация</button><button className={mode==='login'?'active':''} onClick={()=>navigate('login')}>Вход</button></nav><h2>{mode==='register'?'Создать пользователя':'Войти в систему'}</h2><form onSubmit={submit}><label>Логин<input value={login} onChange={e=>setLogin(e.target.value)} required autoComplete="username" /></label><label>Пароль<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required autoComplete={mode==='register'?'new-password':'current-password'}/></label>{mode==='register'&&<small>От 8 символов: A–Z, a–z, цифра и специальный символ.</small>}<button className="primary">{mode==='register'?'Зарегистрироваться':'Войти'}</button></form>{message&&<p role="status" className={error?'bad':'good'}>{message}</p>}</section>:<section><div className="top"><div><h2>Защищаемые ресурсы</h2><p>Пользователь: <b>{session.login}</b> · Допуск: <b>{session.clearance}</b></p></div><button onClick={()=>{setSession(null);setResults({});navigate('login')}}>Выйти</button></div><p>public &lt; internal &lt; confidential &lt; secret</p>{resources.map(r=><article key={r.id}><div className="top"><div><h3>{r.title}</h3><small>{r.classification} · <b className={r.allowed?'green':'red'}>{r.allowed?'Доступ разрешён':'Доступ запрещён'}</b></small></div><button onClick={()=>open(r)}>Проверить доступ</button></div>{results[r.id]&&<p className={results[r.id].ok?'good':'bad'}>{results[r.id].text}</p>}</article>)}</section>}<footer>MAC · Проверка доступа выполняется на backend</footer></main>
}
createRoot(document.getElementById('root')).render(<App/>);
