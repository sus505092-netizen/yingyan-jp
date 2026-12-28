"""Canonical Symphony input shared by preview, copy, and submission."""
import json,re

def encode(text,values,items):
    counts={'image':0,'video':0}
    bindings={}
    for i,item in enumerate(items,1):
        kind='video' if i==2 or item.get('video') else 'image'
        counts[kind]+=1
        bindings[f'参考{i}']=f'@{kind} {counts[kind]}'
    rules={}
    shots=[]
    title=[]
    notes=[]
    fields=('镜头','表现','口播','环境','声音','要求')
    for line in text.splitlines():
        if not line.strip():continue
        time=re.fullmatch(r'(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)秒',line)
        if time:
            shots.append({'起始秒':float(time[1]),'结束秒':float(time[2])})
            continue
        key,sep,value=line.partition('：')
        if sep and key in bindings:
            if key in rules:raise ValueError('参考编号重复，请检查指令')
            rules[key]=value
        elif sep and shots and key in fields:
            shots[-1][key]=value
        elif shots:
            notes.append(line)
        else:
            title.append(line)
    if list(rules)!=list(bindings):raise ValueError('指令与参考素材编号不一致')
    if not shots or any(not all(s.get(f) for f in fields) for s in shots):
        raise ValueError('分镜内容不完整，请检查原稿')
    config={'模型':values['model'],'时长秒':values['seconds'],'画幅':values['ratio'],
            '分辨率':values['resolution'],'音频':values['audio']}
    if '【任务目标】' in text:config['成片秒']=shots[-1]['结束秒']
    obj={'素材':bindings,'参数':config,'任务':title,'参考规则':rules,'分镜':shots,'全片要求':notes}
    prompt=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    if len(prompt.encode('utf-16-le'))//2>3500:raise ValueError('Symphony JSON 超过 3500 字符，请精简原稿后重试')
    return prompt
