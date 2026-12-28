rows="""日语|姿勢矯正ベルト/猫背ベルト|バタフライ枕/首サポート枕|布団クリーナー/ダニ取り掃除機|着圧ソックス/着圧靴下|衣類スチーマー/ハンディスチーマー|スマートタグ/紛失防止タグ|着圧レギンス/着圧スパッツ|使い方
中文|矫姿带/背部姿势带|蝴蝶枕/护颈枕|除螨仪/床铺吸尘器|压力袜/弹力袜|挂烫机/手持熨烫机|防丢器/行李防丢标签|压力裤/加压打底裤|实测
英语|posture corrector/back posture brace|butterfly pillow/contour neck pillow|mattress vacuum/bed vacuum cleaner|compression socks/flight socks|garment steamer/handheld clothes steamer|item tracker/luggage finder tag|compression leggings/compression tights|honest review
韩语|자세교정밴드/바른자세 밴드|나비베개/경추베개|침구청소기/매트리스 청소기|압박스타킹/압박양말|스팀다리미/핸디형 다리미|스마트태그/분실방지 태그|압박레깅스/압박타이즈|사용 후기
泰语|สายรัดหลัง/เสื้อพยุงหลัง|หมอนผีเสื้อ/หมอนรองคอ|เครื่องดูดไรฝุ่น/เครื่องดูดฝุ่นที่นอน|ถุงเท้ารัดกล้ามเนื้อ/ถุงน่องรัดขา|เตารีดไอน้ำ/เครื่องรีดผ้าไอน้ำ|แท็กกันหาย/อุปกรณ์ตามหากุญแจ|เลกกิ้งกระชับ/กางเกงรัดกล้ามเนื้อ|รีวิว
越南语|đai chống gù/đai giữ thẳng lưng|gối cánh bướm/gối công thái học|máy hút bụi đệm/máy hút bụi giường|tất nén/vớ áp lực|bàn ủi hơi nước/bàn là cầm tay|thẻ chống thất lạc/móc tìm chìa khóa|quần legging nén/quần bó cơ|cách dùng
印尼语|penyangga postur/korset punggung|bantal kupu kupu/bantal leher ergonomis|vacuum kasur/penyedot debu kasur|kaos kaki kompresi/stocking kompresi|setrika uap/steamer baju|pelacak barang/tag koper|legging kompresi/celana kompresi|cara pakai
马来语|pembetul postur/penyokong belakang|bantal rama rama/bantal leher|vakum tilam/penyedut habuk tilam|stokin mampatan/stokin kompresi|seterika wap/steamer baju|penjejak barang/tag beg|seluar mampatan/legging kompresi|cara guna
菲律宾语|posture corrector/pang tuwid ng likod|butterfly pillow/unan sa leeg|bed vacuum/panlinis ng kutson|compression socks/medyas pang biyahe|garment steamer/plantsang de singaw|tracker ng gamit/key finder|compression leggings/masikip na leggings|paano gamitin
西班牙语|corrector de postura/faja postural|almohada mariposa/almohada cervical|aspiradora de colchones/aspirador de ácaros|calcetines de compresión/medias de compresión|plancha vertical/vaporizador de ropa|localizador de llaves/rastreador de maletas|leggings de compresión/mallas compresivas|cómo se usa
葡萄牙语|corretor postural/colete de postura|travesseiro borboleta/almofada cervical|aspirador de colchão/aspirador de cama|meia de compressão/meia elástica|passadeira a vapor/ferro vertical|localizador de chaves/rastreador de malas|legging de compressão/calça de compressão|vale a pena
法语|correcteur de posture/redresse dos|oreiller papillon/oreiller cervical|aspirateur matelas/aspirateur anti acariens|chaussettes de compression/bas de contention|défroisseur vapeur/défroisseur à main|localisateur de clés/balise pour bagages|legging de compression/collant de compression|avis et test
德语|Geradehalter/Haltungstrainer Rücken|Schmetterlingskissen/Nackenstützkissen|Milbensauger/Matratzensauger|Kompressionsstrümpfe/Reisesocken|Dampfglätter/Steamer Kleidung|Schlüsselfinder/Koffer Tracker|Kompressionsleggings/Kompressionshose|im Test
意大利语|correttore posturale/fascia postura|cuscino farfalla/cuscino cervicale|aspira acari/aspirapolvere per materassi|calze a compressione/calze elastiche|stiratore verticale/ferro da stiro verticale|trova chiavi/localizzatore valigia|leggings a compressione/collant compressivi|come si usa
阿拉伯语|حزام تعديل الظهر/مشد الظهر|وسادة الفراشة/مخدة الرقبة|مكنسة المراتب/مكنسة الفراش|جوارب ضاغطة/شرابات ضغط|مكواة بخار/مكواة عمودية|جهاز تتبع الأغراض/ميدالية العثور على المفاتيح|بنطلون ضاغط/ليغنز رياضي ضاغط|طريقة استخدام"""
terms={i:{} for i in range(1,8)}
for row in rows.splitlines():
 lang,*words,tail=row.split('|')
 assert len(words)==7
 for i,pair in enumerate(words,1):
  a,b=pair.split('/')
  terms[i][lang]=[a,b,(tail+' '+a if lang in ('泰语','阿拉伯语','印尼语','马来语','菲律宾语','越南语','西班牙语') else a+' '+tail),'#'+a.replace(' ','')]
languages=list(terms[1])

