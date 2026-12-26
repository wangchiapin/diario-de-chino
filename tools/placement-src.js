/* 能力分級測驗的題目原稿（繁體）。改題目改這裡，再跑 node tools/build-placement.js 產生 placement-bank.js。
   V 單字：[詞, 正確, 錯1, 錯2, 錯3]，選項寫「西文|英文」。單字的級照八千詞（levels-data.js）。
   W 選詞填空（算單字題，正確答案的級照八千詞）：[句子（＿＿是空格）, 正確, 錯1, 錯2, 錯3]
   G 填空：[句子（＿＿是空格）, 正確, 錯1, 錯2, 錯3]
   C 選正確的句子：[正確, 錯1, 錯2, 錯3]
   O 排句子：[西文|英文, [詞塊], [正確答案…]]（第一個答案用來標拼音，所有說得通的排法都要列）
   R 閱讀：{ t:短文, q:[[題目, 正確, 錯1, 錯2, 錯3], …] }
   錯的選項要像學生真的會選錯的：同一個字、長得像、意思同一類；選項長短要差不多，
   而且不看題目時，四個選項看起來要一樣可能（不要只有錯的選項用「永遠、完全、從來不」這種極端的字）。 */
module.exports = {
1: { name: 'Pre-A1',
 V: [
  ['謝謝', 'gracias|thank you', 'perdón|sorry', 'de nada|you\'re welcome', 'hasta luego|see you later'],
  ['老師', 'profesor|teacher', 'estudiante|student', 'médico|doctor', 'compañero|classmate'],
  ['今天', 'hoy|today', 'este año|this year', 'ayer|yesterday', 'mañana|tomorrow'],
  ['便宜', 'barato|cheap', 'cómodo|convenient', 'caro|expensive', 'fácil|easy'],
  ['附近', 'aquí cerca|nearby', 'al fondo|at the back', 'a la derecha|on the right', 'en el medio|in the middle'],
  ['醫院', 'hospital|hospital', 'médico|doctor', 'escuela|school', 'restaurante|restaurant'],
  ['開車', 'conducir|to drive', 'empezar|to begin', 'abrir la puerta|to open the door', 'ir en autobús|to take the bus'],
  ['認識', 'conocer a alguien|to know someone', 'presentar a alguien|to introduce someone', 'estudiar en casa|to study at home', 'practicar un deporte|to play a sport'],
  ['睡覺', 'dormir|to sleep', 'levantarse|to get up', 'creer|to think, to believe', 'ducharse|to shower'],
  ['因為', 'porque|because', 'por eso|so, therefore', 'aunque|although', 'además|besides']],
 G: [
  ['你是學生＿＿？', '嗎', '的', '什麼', '也'],
  ['我＿＿是老師。', '不', '沒', '別', '沒有'],
  ['他有兩＿＿書。', '本', '張', '件', '杯'],
  ['我們＿＿學校學中文。', '在', '是', '有', '裡'],
  ['我是學生，他＿＿是學生。', '也', '和', '很', '沒'],
  ['我昨天＿＿朋友去看電影。', '跟', '也', '在', '給'],
  ['我＿＿兩個姊姊。', '有', '是', '在', '很'],
  ['你今年幾＿＿？', '歲', '年', '號', '點'],
  ['你想喝＿＿？', '什麼', '怎麼', '誰', '哪裡'],
  ['這是我＿＿書。', '的', '了', '是', '有']],
 R: [
  { t: '我叫小美。我是學生。我家有四口人：爸爸、媽媽、哥哥和我。我喜歡吃蘋果。', q: [
   ['¿Quién vive en la familia de 小美?|Who is in 小美\'s family?', 'un hermano mayor|an older brother', 'un hermano menor|a younger brother', 'una hermana mayor|an older sister', 'una hermana menor|a younger sister'],
   ['¿Qué le gusta a 小美?|What does 小美 like?', 'las manzanas|apples', 'las naranjas|oranges', 'los plátanos|bananas', 'las uvas|grapes']] },
  { t: '今天星期六，天氣很好。我和朋友去公園。我們在公園玩，也喝了水。', q: [
   ['¿Qué día es hoy?|What day is it today?', 'sábado|Saturday', 'domingo|Sunday', 'viernes|Friday', 'jueves|Thursday'],
   ['¿Qué hicieron en el parque?|What did they do in the park?', 'beber agua|drink water', 'comer fruta|eat fruit', 'tomar café|drink coffee', 'estudiar chino|study Chinese']] }] },
2: { name: 'A1',
 V: [
  ['生病', 'ponerse enfermo|to get sick', 'ponerse nervioso|to get nervous', 'hacerse una herida|to get injured', 'tomarse un descanso|to take a break'],
  ['請假', 'pedir permiso para faltar|to ask for time off', 'invitar a comer a alguien|to treat someone to a meal', 'hacer una pregunta en clase|to ask a question in class', 'irse de viaje al extranjero|to travel abroad'],
  ['郵局', 'oficina de correos|post office', 'correo electrónico|e-mail', 'comisaría de policía|police station', 'oficina de la empresa|company office'],
  ['記得', 'recordar|to remember', 'decidir|to decide', 'contestar|to answer', 'desear|to wish'],
  ['受傷', 'hacerse daño|to get hurt', 'resfriarse|to catch a cold', 'enfadarse|to get angry', 'tener sueño|to be sleepy'],
  ['參觀', 'visitar (un lugar)|to visit (a place)', 'participar (en algo)|to take part (in something)', 'invitar (a alguien)|to invite (someone)', 'actuar (en un teatro)|to perform (on stage)'],
  ['安靜', 'silencioso|quiet', 'peligroso|dangerous', 'limpio|clean', 'cómodo|comfortable'],
  ['司機', 'conductor|driver', 'policía|police officer', 'obrero|factory worker', 'enfermero|nurse'],
  ['舒服', 'cómodo, a gusto|comfortable', 'sano, en forma|healthy, fit', 'fácil, sencillo|easy, simple', 'bonito, guapo|pretty, handsome'],
  ['作業', 'tarea de clase|homework', 'trabajo de oficina|office work', 'examen final|final exam', 'libro de texto|textbook']],
 G: [
  ['他比我＿＿高。', '更', '很', '最', '太'],
  ['我＿＿去過日本。', '沒', '不', '別', '很'],
  ['因為下雨，＿＿我們不去公園了。', '所以', '可是', '或是', '以後'],
  ['他在＿＿電話，請等一下。', '打', '說', '做', '開'],
  ['你會＿＿中文嗎？', '說', '說話', '告訴', '問'],
  ['你想喝茶＿＿咖啡？', '還是', '可是', '所以', '就是'],
  ['我們三個人＿＿是學生。', '都', '很', '太', '跟'],
  ['他中文說＿＿很好。', '得', '的', '了', '過'],
  ['我＿＿家走路去學校。', '從', '在', '給', '是'],
  ['昨天我買＿＿一本書。', '了', '著', '得', '嗎']],
 R: [
  { t: '小王昨天感冒了，所以沒有去上班。他去醫院看醫生，醫生說他要多休息，也要多喝水。今天他在家睡了一整天。', q: [
   ['¿Qué hizo 小王 ayer?|What did 小王 do yesterday?', 'Fue al médico.|He went to the doctor.', 'Fue a trabajar.|He went to work.', 'Durmió todo el día.|He slept all day.', 'Visitó a un amigo.|He visited a friend.'],
   ['¿Qué hizo hoy?|What did he do today?', 'dormir en casa|sleep at home', 'trabajar en casa|work at home', 'ir al hospital|go to the hospital', 'ver a un amigo|see a friend']] },
  { t: '我的朋友下個月要結婚。我想買一個禮物給他和他的女朋友。我問他的女朋友，她說他們都喜歡喝茶，我就買了一盒茶。', q: [
   ['¿A quién le preguntó antes de comprar el regalo?|Who did they ask before buying the gift?', 'a la novia de su amigo|their friend\'s girlfriend', 'al amigo que se casa|the friend getting married', 'a su propia novia|their own girlfriend', 'a la madre de su amigo|their friend\'s mother'],
   ['¿Por qué compró té?|Why did they buy tea?', 'Les gusta a los dos.|They both like it.', 'Estaba de oferta.|It was on sale.', 'Se lo pidió su amigo.|Their friend asked for it.', 'Es típico en las bodas.|It is typical at weddings.']] }] },
3: { name: 'A2',
 V: [
  ['經常', 'con frecuencia|often', 'de repente|suddenly', 'al principio|at first', 'por casualidad|by chance'],
  ['擔心', 'preocuparse|to worry', 'enfadarse|to get angry', 'entristecerse|to become sad', 'sorprenderse|to be surprised'],
  ['討論', 'debatir|to discuss', 'avisar|to notify', 'explicar|to explain', 'celebrar|to celebrate'],
  ['辛苦', 'duro, cansado|hard, tiring', 'amargo, ácido|bitter, sour', 'triste, solo|sad, lonely', 'pobre, humilde|poor, humble'],
  ['遲到', 'llegar tarde|to arrive late', 'acabar de llegar|to have just arrived', 'salir antes de hora|to leave early', 'faltar a clase|to miss class']],
 W: [
  ['你週末＿＿做什麼？', '打算', '打掃', '打開', '打球'],
  ['他教了十年書，很有＿＿。', '經驗', '經過', '已經', '經常'],
  ['客人對我們的服務很＿＿。', '滿意', '願意', '同意', '生意'],
  ['抽菸會＿＿身體健康。', '影響', '印象', '電影', '發現'],
  ['我的手機又壞了，真＿＿！', '麻煩', '辛苦', '認真', '害羞']],
 G: [
  ['對我＿＿，中文的聲調最難。', '來說', '來看', '以後', '起來'],
  ['我的手機＿＿他弄壞了。', '被', '把', '對', '比'],
  ['請你＿＿這個字念一遍。', '把', '被', '對', '比'],
  ['天氣＿＿冷了。', '越來越', '一直', '常常', '從來'],
  ['除了英文以外，他＿＿會說日文。', '還', '才', '最', '再'],
  ['我一到家，＿＿開始做飯。', '就', '才', '還', '再'],
  ['飯太多了，我吃不＿＿。', '完', '到', '懂', '見'],
  ['今天他＿＿我早到十分鐘。', '比', '被', '對', '從'],
  ['我學中文學＿＿兩年了。', '了', '著', '得', '在'],
  ['門開＿＿，你可以進去。', '著', '到', '得', '在']],
 R: [
  { t: '我以前不習慣臺灣的天氣，夏天又熱又溼，常常下雨。不過現在我已經習慣了。我經常騎腳踏車去上課，下雨的時候就帶雨衣。', q: [
   ['¿Qué ha cambiado?|What has changed?', 'Se ha acostumbrado al clima.|They have got used to the climate.', 'Se ha comprado una bicicleta.|They have bought a bicycle.', 'Se ha mudado a otra ciudad.|They have moved to another city.', 'Ha empezado a ir en metro.|They have started taking the metro.'],
   ['¿Qué hace cuando llueve?|What do they do when it rains?', 'Lleva un impermeable.|They bring a raincoat.', 'Lleva un paraguas.|They bring an umbrella.', 'Espera a que pare.|They wait for it to stop.', 'Toma el autobús.|They take the bus.']] },
  { t: '小林打算明年去臺灣學中文。他問了很多朋友，大家都建議他先學一點拼音。所以他現在每天花三十分鐘看影片學拼音，雖然有點難，但是他覺得很有意思。', q: [
   ['¿Por qué estudia pinyin ahora?|Why is he studying pinyin now?', 'Se lo aconsejaron sus amigos.|His friends advised it.', 'Se lo exige su nueva escuela.|His new school requires it.', 'Lo necesita para su trabajo.|He needs it for work.', 'Quiere enseñárselo a sus amigos.|He wants to teach it to friends.'],
   ['¿Cómo estudia pinyin?|How does he study pinyin?', 'con videos|with videos', 'con un libro|with a book', 'con sus amigos|with his friends', 'con un profesor|with a teacher']] }] },
4: { name: 'B1',
 V: [
  ['道歉', 'pedir perdón|to apologize', 'dar las gracias|to say thank you', 'despedirse|to say goodbye', 'mostrar compasión|to show pity'],
  ['抱怨', 'quejarse|to complain', 'disculparse|to apologize', 'abrazarse|to hug', 'arrepentirse|to regret'],
  ['得意', 'orgulloso de sí mismo|proud of oneself', 'interesado en algo|interested in something', 'de acuerdo con alguien|in agreement with someone', 'inseguro de sí mismo|unsure of oneself'],
  ['故意', 'a propósito|on purpose', 'por casualidad|by chance', 'de buena gana|willingly', 'por costumbre|out of habit'],
  ['打聽', 'averiguar preguntando|to ask around', 'escuchar con atención|to listen carefully', 'llamar por teléfono|to make a phone call', 'interrumpir al que habla|to interrupt a speaker']],
 W: [
  ['你去超市的時候，可以＿＿幫我買牛奶嗎？', '順便', '隨便', '方便', '不便'],
  ['我剛搬來，對這裡還不＿＿。', '熟悉', '認識', '知道', '記得'],
  ['對不起，是我＿＿了你的意思。', '誤會', '錯誤', '失誤', '耽誤'],
  ['教小孩要很有＿＿。', '耐心', '擔心', '細心', '粗心'],
  ['我來臺灣半年了，已經＿＿這裡的生活了。', '適應', '適合', '合適', '舒適']],
 G: [
  ['＿＿天氣多冷，他每天都去跑步。', '不管', '雖然', '既然', '除了'],
  ['你帶把傘吧，＿＿淋溼。', '以免', '以便', '以後', '難怪'],
  ['＿＿你提醒我，我才沒遲到。', '幸虧', '既然', '萬一', '難怪'],
  ['我以為他會生氣，沒想到他＿＿笑了。', '反而', '而且', '果然', '難怪']],
 C: [
  ['我把書放在桌子上了。', '我把書在桌子上放了。', '我把放書在桌子上了。', '我放把書在桌子上了。'],
  ['他說中文說得很流利。', '他說中文得很流利。', '他說得中文很流利。', '他很流利得說中文。'],
  ['我等了他兩個小時。', '我兩個小時等了他。', '我等他了兩個小時。', '我等了兩個小時他。']],
 O: [
  ['Ni siquiera tiene tiempo para comer.|He doesn\'t even have time to eat.', ['他', '連', '吃飯的時間', '都', '沒有'], ['他連吃飯的時間都沒有', '連吃飯的時間他都沒有']],
  ['Cuanto más come, más quiere comer.|The more he eats, the more he wants to eat.', ['他', '越', '吃', '越', '想吃'], ['他越吃越想吃']],
  ['Compré el libro que me recomendaste.|I bought the book you recommended.', ['我', '買了', '你', '推薦的', '那本書'], ['我買了你推薦的那本書', '你推薦的那本書我買了']]],
 R: [
  { t: '上個星期我和同事因為一個小誤會吵了架。我本來想等他先道歉，但是後來我覺得吵架很浪費時間，所以主動去找他談。他聽了以後也很不好意思，我們很快就和好了。', q: [
   ['¿Por qué dio el narrador el primer paso?|Why did the narrator take the first step?', 'No quería perder más tiempo.|They didn\'t want to waste more time.', 'Se dio cuenta de su error.|They realized their own mistake.', 'Un amigo se lo aconsejó.|A friend advised it.', 'Tenían un trabajo pendiente.|They had work to finish together.'],
   ['¿Cómo reaccionó el compañero?|How did the colleague react?', 'Le dio algo de vergüenza.|He felt a bit embarrassed.', 'Le explicó sus motivos.|He explained his reasons.', 'Le agradeció el gesto.|He thanked the narrator for it.', 'Le pidió tiempo para pensar.|He asked for time to think.']] },
  { t: '雖然現在網路購物很方便，但是我還是喜歡去市場買菜。市場裡的菜比較新鮮，而且老闆常常會多送我一點。幸虧我家附近就有一個傳統市場，不然我可能也會習慣在網路上買了。', q: [
   ['¿Qué haría si no tuviera un mercado cerca?|What would they do without a market nearby?', 'Quizá compraría por internet.|Maybe shop online.', 'Quizá iría a un supermercado.|Maybe go to a supermarket.', 'Quizá se mudaría de barrio.|Maybe move to another area.', 'Quizá cultivaría sus verduras.|Maybe grow their own vegetables.'],
   ['¿Qué suele hacer el vendedor?|What does the seller usually do?', 'Le da algo más de verdura.|He adds some extra vegetables.', 'Le hace un pequeño descuento.|He gives a small discount.', 'Le guarda lo más fresco.|He sets aside the freshest ones.', 'Le recomienda recetas.|He recommends recipes.']] }] },
5: { name: 'B2',
 V: [
  ['妥協', 'ceder, transigir|to compromise', 'cooperar, ayudar|to cooperate, to help', 'insistir, empeñarse|to insist', 'organizar, coordinar|to organize, to coordinate'],
  ['違反', 'infringir|to violate', 'oponerse|to oppose', 'reflejar|to reflect', 'repetir|to repeat'],
  ['疏忽', 'descuido|oversight', 'desprecio|contempt', 'lejanía|remoteness', 'sorpresa repentina|sudden surprise'],
  ['打擾', 'molestar a alguien|to disturb someone', 'preguntar por alguien|to ask about someone', 'pegar a alguien|to hit someone', 'saludar a alguien|to greet someone'],
  ['諷刺', 'burlarse con ironía|to mock with irony', 'exagerar los hechos|to exaggerate the facts', 'pinchar con una aguja|to prick with a needle', 'halagar por interés|to flatter for gain']],
 W: [
  ['他＿＿了三次才拿到簽證。', '申請', '邀請', '請假', '請教'],
  ['你要＿＿這個機會，不要輕易放棄。', '珍惜', '可惜', '愛惜', '珍貴'],
  ['她的手指很＿＿，彈鋼琴彈得很快。', '靈活', '活潑', '熱烈', '生動'],
  ['這個機會是他自己＿＿來的。', '爭取', '爭論', '爭吵', '戰爭'],
  ['他說的話前後＿＿，沒有人相信他。', '矛盾', '糾紛', '爭執', '誤解']],
 G: [
  ['＿＿在家抱怨，不如出去走走。', '與其', '寧可', '即使', '除非'],
  ['＿＿你已經決定了，我就不多說了。', '既然', '即使', '除非', '無論'],
  ['這個問題連老師都不會，＿＿是學生呢？', '何況', '反而', '居然', '以便'],
  ['便宜的東西＿＿不好，要看你怎麼選。', '不見得', '不得了', '了不起', '來不及']],
 C: [
  ['除非你道歉，否則他不會原諒你。', '除非你道歉，否則他會原諒你。', '除非你道歉，所以他不會原諒你。', '除非你不道歉，否則他不會原諒你。'],
  ['他寧可走路，也不願意坐計程車。', '他寧可走路，就不願意坐計程車。', '他與其走路，也不願意坐計程車。', '他既然走路，也不願意坐計程車。'],
  ['再不走，我們就趕不上末班車了。', '再不走，我們就趕得上末班車了。', '再不走，我們才趕不上末班車了。', '不再走，我們就趕得上末班車了。']],
 O: [
  ['Aunque me lo regales, no lo quiero.|Even if you give it to me, I don\'t want it.', ['就算', '你', '送我', '我', '也', '不要'], ['就算你送我我也不要', '你就算送我我也不要', '我就算你送我也不要']],
  ['Nadie sabe mejor que él cómo resolver este problema.|Nobody knows better than him how to solve this problem.', ['沒有人', '比', '他', '更清楚', '怎麼解決', '這個問題'], ['沒有人比他更清楚怎麼解決這個問題', '沒有人比他更清楚這個問題怎麼解決', '這個問題沒有人比他更清楚怎麼解決', '怎麼解決這個問題沒有人比他更清楚', '這個問題怎麼解決沒有人比他更清楚']],
  ['El profesor me hizo leer el texto tres veces.|The teacher made me read the text three times.', ['老師', '讓我', '把課文', '念了', '三遍'], ['老師讓我把課文念了三遍', '老師把課文讓我念了三遍']]],
 R: [
  { t: '現在很多公司開始實行彈性上班制度，員工可以自己安排上下班的時間。這種做法看起來很靈活，不過也有人批評，認為界線變得模糊，下班以後還是會被要求回覆訊息。與其說是自由，不如說是另一種形式的控制。', q: [
   ['Según los críticos, ¿cuál es el problema?|According to critics, what is the problem?', 'Se sigue trabajando fuera del horario.|People keep working after hours.', 'Cuesta coordinarse con los compañeros.|It is hard to coordinate with colleagues.', 'Los jefes reciben demasiados mensajes.|Bosses get too many messages.', 'Algunos empleados rinden menos en casa.|Some employees get less done at home.'],
   ['¿Qué dice la última frase sobre esa libertad?|What does the last sentence say about that freedom?', 'que es solo aparente|that it only seems real', 'que habría que ampliarla|that it should be extended', 'que beneficia a ambas partes|that it benefits both sides', 'que pocos saben aprovecharla|that few know how to use it']] },
  { t: '很多人以為節省就是不花錢，其實不然。真正的節省，是把錢花在值得的地方，避免不必要的浪費。比如，與其買很多便宜卻很快就壞的東西，不如買一件品質好、能用很久的。', q: [
   ['Según el autor, ¿qué compra sería un buen ahorro?|According to the author, which purchase would be real saving?', 'un abrigo caro que usarás diez años|an expensive coat you will wear for ten years', 'un abrigo barato que está de moda|a cheap coat that is in fashion', 'tres abrigos de oferta para poder variar|three coats on sale, so you can alternate them', 'ninguno: seguir con el abrigo roto|none: keep wearing the torn coat'],
   ['¿Qué idea común corrige el texto?|What common idea does the text correct?', 'que ahorrar es no gastar|that saving means not spending', 'que lo barato dura poco|that cheap things don\'t last', 'que la calidad es importante|that quality matters', 'que hay que evitar el desperdicio|that waste should be avoided']] }] },
6: { name: 'C1',
 V: [
  ['敷衍', 'cumplir sin ningún interés|to go through the motions', 'mentir sin ninguna vergüenza|to lie shamelessly', 'ayudar sin pedir nada|to help asking nothing in return', 'hablar sin parar|to talk nonstop'],
  ['挑剔', 'quisquilloso|picky', 'provocador|provocative', 'travieso|mischievous', 'privilegiado|privileged'],
  ['衝動', 'impulsivo|impulsive', 'conmovido|moved, touched', 'conflictivo|quarrelsome', 'enérgico|energetic'],
  ['固執', 'terco|stubborn', 'sólido|solid', 'estricto|strict', 'puntual|punctual'],
  ['趨勢', 'tendencia|trend', 'ventaja|advantage', 'postura|posture', 'poder, autoridad|power, authority']],
 W: [
  ['他沒有＿＿打扮，穿了一件普通的衣服就來了。', '刻意', '刻薄', '深刻', '刻苦'],
  ['父母太＿＿孩子，孩子反而學不會負責。', '縱容', '從容', '形容', '容納'],
  ['這麼重要的決定，你不應該這麼＿＿。', '草率', '簡陋', '粗糙', '潦草'],
  ['他想用禮物＿＿自己犯的錯。', '彌補', '補充', '補習', '補助'],
  ['聽到落選的消息，他感到十分＿＿。', '沮喪', '喪失', '悲慘', '慘重']],
 G: [
  ['＿＿再給他一次機會，結果恐怕也一樣。', '縱使', '以免', '況且', '從而'],
  ['他的想法＿＿有道理，做起來卻不容易。', '固然', '何必', '難免', '未免'],
  ['公司改善了工作環境，＿＿提高了員工的效率。', '從而', '反之', '縱使', '以免'],
  ['你既然有興趣，＿＿親自去試試看。', '不妨', '不禁', '不料', '不愧']],
 C: [
  ['他不但沒有道歉，反而怪我多事。', '他不但已經道歉，反而怪我多事。', '他反而沒有道歉，不但怪我多事。', '他不但沒有道歉，何況怪我多事。'],
  ['要不是你提醒我，我早就忘了。', '要不是你提醒我，我就不會忘了。', '要不是你沒提醒我，我早就忘了。', '要是你提醒我了，我早就忘了。'],
  ['我差點沒趕上火車，還好我跑得快。', '我差點趕上了火車，還好我跑得快。', '我差點沒趕上火車，可惜我跑得快。', '我差點趕上了火車，難怪我跑得快。']],
 O: [
  ['No es que no quiera ayudarte, sino que de verdad no puedo.|It\'s not that I don\'t want to help you; I really can\'t.', ['我', '並不是', '不想', '幫你', '而是', '真的', '沒辦法'], ['我並不是不想幫你而是真的沒辦法', '並不是我不想幫你而是真的沒辦法', '並不是不想幫你而是我真的沒辦法']],
  ['En vez de quejarte del entorno, mejor cambia tú primero.|Rather than complaining about your surroundings, change yourself first.', ['與其', '抱怨', '環境', '不如', '先', '改變', '自己'], ['與其抱怨環境不如先改變自己']],
  ['Lo que dijo no tiene nada que ver con el tema de hoy.|What he said has nothing to do with today\'s topic.', ['他', '說的話', '跟', '今天的主題', '毫無', '關係'], ['他說的話跟今天的主題毫無關係', '今天的主題跟他說的話毫無關係']]],
 R: [
  { t: '近年來，不少年輕人對「躺平」這種生活態度產生了興趣。他們並非不想努力，而是對過度競爭的環境感到疲憊。對他們而言，穩定的生活固然重要，但是如果必須以犧牲健康和時間為代價，未必值得。這種趨勢也引發了社會的廣泛討論。', q: [
   ['¿Cómo explica el texto la actitud de estos jóvenes?|How does the text explain these young people\'s attitude?', 'Los ha agotado tanta competencia.|So much competition has worn them out.', 'Prefieren dedicarse a su familia.|They prefer to devote themselves to family.', 'Los sueldos ya no les compensan.|Salaries no longer make it worthwhile.', 'Han crecido con más comodidades.|They grew up with more comforts.'],
   ['¿Qué piensan ellos de una vida estable?|What do they think of a stable life?', 'Puede salir demasiado cara.|It can cost too much.', 'Es propia de otra generación.|It belongs to another generation.', 'Se logra a base de sacrificios.|It is achieved through sacrifice.', 'Es el requisito para descansar.|It is a requirement for resting.']] },
  { t: '語言學家指出，一個人如果長期依賴翻譯軟體，反而容易忽略語言背後的文化脈絡。凡是與文化有關的表達，例如成語或俗語，機器往往只能翻出字面意思，難免失去原有的味道。因此，學習者不應該完全依賴工具，而應該主動接觸真實的語境。', q: [
   ['¿Qué caso ilustra mejor el problema descrito?|Which case best illustrates the problem described?', 'un refrán traducido palabra por palabra|a proverb translated word for word', 'un número mal copiado por el programa|a number miscopied by the program', 'un texto largo traducido con lentitud|a long text translated slowly', 'un término técnico sin equivalente|a technical term with no equivalent'],
   ['¿Con qué consejo estaría de acuerdo el lingüista?|Which advice would the linguist agree with?', 'Busca situaciones reales de uso.|Look for real situations of use.', 'Elige un traductor de más calidad.|Choose a better quality translator.', 'Comprueba todo en un diccionario.|Check everything in a dictionary.', 'Aprende el vocabulario por temas.|Learn vocabulary by topic.']] }] }
};
