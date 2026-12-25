/* 能力分級測驗的題目原稿（繁體）。改題目改這裡，再跑 node tools/build-placement.js 產生 placement-bank.js。
   V 單字：[詞, 正確, 錯1, 錯2, 錯3]，選項寫「西文|英文」。單字的級照八千詞（levels-data.js）。
   G 填空：[句子（＿＿是空格）, 正確, 錯1, 錯2, 錯3]
   C 選正確的句子：[正確, 錯1, 錯2, 錯3]
   O 排句子：[西文|英文, [詞塊], [正確答案…]]（第一個答案用來標拼音，所有說得通的排法都要列）
   R 閱讀：{ t:短文, q:[[題目, 正確, 錯1, 錯2, 錯3], …] }
   錯的選項要像學生真的會選錯的：同一個字、長得像、意思同一類；選項長短要差不多。 */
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
   ['¿Qué es verdad sobre 小美?|What is true about 小美?', 'Es estudiante.|She is a student.', 'Es profesora.|She is a teacher.', 'No come fruta.|She doesn\'t eat fruit.', 'Vive sola.|She lives alone.']] },
  { t: '今天星期六，天氣很好。我和朋友去公園。我們在公園玩，也喝了水。', q: [
   ['¿Qué día es hoy?|What day is it today?', 'sábado|Saturday', 'domingo|Sunday', 'viernes|Friday', 'jueves|Thursday'],
   ['¿Con quién fue al parque?|Who did they go to the park with?', 'con un amigo|with a friend', 'con su madre|with their mother', 'con su hijo|with their son', 'con un profesor|with a teacher']] }] },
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
   ['¿Qué ha hecho hoy?|What has he done today?', 'quedarse en casa|stay at home', 'volver al hospital|go back to the hospital', 'volver al trabajo|go back to work', 'salir a comprar agua|go out to buy water']] },
  { t: '我的朋友下個月要結婚。我想買一個禮物給他和他的女朋友。我問他的女朋友，她說他們都喜歡喝茶，我就買了一盒茶。', q: [
   ['¿A quién le preguntó antes de comprar el regalo?|Who did they ask before buying the gift?', 'a la novia de su amigo|their friend\'s girlfriend', 'al amigo que se casa|the friend getting married', 'a su propia novia|their own girlfriend', 'a la madre de su amigo|their friend\'s mother'],
   ['¿Por qué compró té?|Why did they buy tea?', 'Les gusta a los dos.|They both like it.', 'Era lo más barato.|It was the cheapest.', 'Lo pidió su amigo.|Their friend asked for it.', 'No había café.|There was no coffee.']] }] },
3: { name: 'A2',
 V: [
  ['打算', 'tener pensado hacer algo|to plan to do something', 'dejar limpio un lugar|to clean a place', 'encender un aparato|to turn on a device', 'llamar a alguien por teléfono|to phone someone'],
  ['經常', 'con frecuencia|often', 'hace un momento|a moment ago', 'al final|in the end', 'por casualidad|by chance'],
  ['經驗', 'experiencia|experience', 'influencia|influence', 'explicación|explanation', 'examen|exam'],
  ['滿意', 'estar satisfecho|to be satisfied', 'estar dispuesto|to be willing', 'estar de acuerdo|to agree', 'estar lleno de comida|to be full (of food)'],
  ['擔心', 'preocuparse|to worry', 'enfadarse|to get angry', 'tener cuidado|to be careful', 'ponerse triste|to become sad'],
  ['討論', 'debatir|to discuss', 'avisar|to notify', 'explicar|to explain', 'celebrar|to celebrate'],
  ['麻煩', 'molestia|trouble', 'peligro|danger', 'prisa|hurry', 'ruido|noise'],
  ['影響', 'influir|to influence', 'aparecer|to appear', 'sonar|to make a sound', 'parecerse|to look alike'],
  ['辛苦', 'duro, cansado|hard, tiring', 'amargo, picante|bitter, spicy', 'triste, solitario|sad, lonely', 'pobre, sin dinero|poor, penniless'],
  ['遲到', 'llegar tarde|to arrive late', 'acabar de llegar|to have just arrived', 'salir antes de hora|to leave early', 'faltar a clase|to miss class']],
 G: [
  ['對我＿＿，中文的聲調最難。', '來說', '來看', '的話', '起來'],
  ['我的手機＿＿他弄壞了。', '被', '把', '對', '比'],
  ['請你＿＿這個字念一遍。', '把', '被', '對', '比'],
  ['天氣＿＿冷了。', '越來越', '一直', '常常', '從來'],
  ['除了英文以外，他＿＿會說日文。', '還', '才', '最', '再'],
  ['我一到家，＿＿開始做飯。', '就', '才', '還', '再'],
  ['這個字太小，我看不＿＿。', '清楚', '起來', '出去', '上來'],
  ['今天他＿＿我早到十分鐘。', '比', '被', '對', '從'],
  ['我學中文學＿＿兩年了。', '了', '著', '得', '在'],
  ['門開＿＿，你可以進去。', '著', '到', '得', '在']],
 R: [
  { t: '我以前不習慣臺灣的天氣，夏天又熱又溼，常常下雨。不過現在我已經習慣了。我經常騎腳踏車去上課，下雨的時候就帶雨衣。', q: [
   ['¿Qué ha cambiado?|What has changed?', 'Ya se ha adaptado al clima.|They have adapted to the climate.', 'Ahora llueve menos que antes.|It rains less than before.', 'El verano ya no es tan húmedo.|Summer is no longer so humid.', 'Ya no va a clase en bicicleta.|They no longer cycle to class.'],
   ['¿Qué hace cuando llueve?|What do they do when it rains?', 'Lleva un impermeable.|They bring a raincoat.', 'Lleva un paraguas grande.|They bring a big umbrella.', 'Va a clase en metro.|They take the metro to class.', 'Se queda en casa.|They stay at home.']] },
  { t: '小林打算明年去臺灣學中文。他問了很多朋友，大家都建議他先學一點拼音。所以他現在每天花三十分鐘看影片學拼音，雖然有點難，但是他覺得很有意思。', q: [
   ['¿Por qué estudia pinyin ahora?|Why is he studying pinyin now?', 'Se lo aconsejaron sus amigos.|His friends advised it.', 'Se lo exige su nueva escuela.|His new school requires it.', 'Lo necesita para su trabajo.|He needs it for work.', 'Quiere enseñárselo a sus amigos.|He wants to teach it to friends.'],
   ['¿Qué opina de aprender pinyin?|What does he think of learning pinyin?', 'Es difícil, pero interesante.|It\'s hard but interesting.', 'Es fácil, pero aburrido.|It\'s easy but boring.', 'Es difícil y además aburrido.|It\'s hard and also boring.', 'Es fácil y además divertido.|It\'s easy and also fun.']] }] },
4: { name: 'B1',
 V: [
  ['道歉', 'pedir perdón|to apologize', 'dar las gracias|to say thank you', 'despedirse|to say goodbye', 'mostrar compasión|to show pity'],
  ['抱怨', 'quejarse|to complain', 'disculparse|to apologize', 'abrazarse|to hug', 'arrepentirse|to regret'],
  ['誤會', 'malentendido|misunderstanding', 'reunión urgente|urgent meeting', 'oportunidad perdida|missed opportunity', 'retraso|delay'],
  ['耐心', 'paciencia|patience', 'confianza|confidence', 'entusiasmo|enthusiasm', 'preocupación|worry'],
  ['熟悉', 'conocer bien algo|to know something well', 'cocinar bien algo|to cook something well', 'aprender algo de memoria|to learn something by heart', 'enterarse de algo|to find out something'],
  ['體貼', 'atento, considerado|thoughtful, considerate', 'pegajoso, adhesivo|sticky, adhesive', 'sano, en buena forma|healthy, in good shape', 'serio, responsable|serious, responsible'],
  ['得意', 'orgulloso de sí mismo|proud of oneself', 'interesado en algo|interested in something', 'de acuerdo con alguien|in agreement with someone', 'inseguro de sí mismo|unsure of oneself'],
  ['故意', 'a propósito|on purpose', 'por casualidad|by chance', 'de buena gana|willingly', 'por costumbre|out of habit'],
  ['順便', 'de paso, aprovechando|while at it, on the way', 'de cualquier manera|any old way', 'en el acto, enseguida|on the spot, right away', 'con facilidad, sin esfuerzo|easily, effortlessly'],
  ['打聽', 'averiguar preguntando|to ask around', 'escuchar con atención|to listen carefully', 'llamar por teléfono|to make a phone call', 'interrumpir al que habla|to interrupt a speaker']],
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
   ['¿Por qué dio el narrador el primer paso?|Why did the narrator take the first step?', 'Le parecía absurdo seguir peleados.|It seemed pointless to keep fighting.', 'Comprendió que la culpa era solo suya.|They realized it was all their own fault.', 'Su compañero ya le había pedido perdón.|The colleague had already apologized.', 'Su jefe le pidió que hablara con él.|Their boss asked them to talk to him.'],
   ['¿Cómo reaccionó el compañero?|How did the colleague react?', 'Sintió algo de vergüenza.|He felt a bit embarrassed.', 'Siguió enfadado unos días.|He stayed angry for days.', 'Prefirió no hablar del tema.|He preferred not to discuss it.', 'Le echó la culpa a otro.|He blamed someone else.']] },
  { t: '雖然現在網路購物很方便，但是我還是喜歡去市場買菜。市場裡的菜比較新鮮，而且老闆常常會多送我一點。幸虧我家附近就有一個傳統市場，不然我可能也會習慣在網路上買了。', q: [
   ['¿Qué haría si no tuviera un mercado cerca?|What would they do without a market nearby?', 'Quizá compraría por internet.|Maybe shop online.', 'Quizá iría a un supermercado.|Maybe go to a supermarket.', 'Quizá se mudaría de barrio.|Maybe move to another area.', 'Quizá cultivaría sus verduras.|Maybe grow their own vegetables.'],
   ['¿Qué relación tiene con los vendedores?|What is their relationship with the sellers?', 'Son generosos con él.|They are generous to them.', 'Le cobran de más.|They overcharge them.', 'Apenas le hablan.|They hardly speak to them.', 'Son sus familiares.|They are relatives.']] }] },
5: { name: 'B2',
 V: [
  ['忍受', 'soportar|to put up with', 'disfrutar|to enjoy', 'aceptar un regalo|to accept a gift', 'resultar herido|to be injured'],
  ['妥協', 'ceder, transigir|to compromise', 'cooperar, ayudar|to cooperate, to help', 'insistir, empeñarse|to insist', 'organizar, coordinar|to organize, to coordinate'],
  ['違反', 'infringir|to violate', 'oponerse|to oppose', 'reflejar|to reflect', 'repetir|to repeat'],
  ['珍惜', 'valorar mucho|to cherish', 'lamentar mucho|to regret deeply', 'ahorrar mucho dinero|to save a lot of money', 'presumir mucho|to show off a lot'],
  ['爭取', 'luchar por conseguir algo|to fight to get something', 'discutir por cualquier cosa|to argue about anything', 'renunciar a un derecho|to give up a right', 'recoger algo del suelo|to pick something up off the floor'],
  ['疏忽', 'descuido|oversight', 'desprecio|contempt', 'lejanía|remoteness', 'sorpresa repentina|sudden surprise'],
  ['矛盾', 'contradicción|contradiction', 'protección|protection', 'casualidad|coincidence', 'tentación|temptation'],
  ['打擾', 'molestar a alguien|to disturb someone', 'preguntar por alguien|to ask about someone', 'pegar a alguien|to hit someone', 'saludar a alguien|to greet someone'],
  ['諷刺', 'burlarse con ironía|to mock with irony', 'exagerar los hechos|to exaggerate the facts', 'pinchar con una aguja|to prick with a needle', 'halagar por interés|to flatter for gain'],
  ['靈活', 'flexible, ágil|flexible, agile', 'alegre, animado|cheerful, lively', 'vivo, con vida|alive, living', 'valiente, audaz|brave, bold']],
 G: [
  ['＿＿在家抱怨，不如出去走走。', '與其', '寧可', '即使', '除非'],
  ['＿＿你已經決定了，我就不多說了。', '既然', '即使', '除非', '無論'],
  ['這個問題連老師都不會，＿＿是學生呢？', '何況', '反而', '居然', '以便'],
  ['便宜的東西＿＿不好，要看你怎麼選。', '不見得', '不得了', '了不起', '來不及']],
 C: [
  ['除非你道歉，否則他不會原諒你。', '除非你道歉，否則他會原諒你。', '除非你道歉，所以他不會原諒你。', '除非你不道歉，否則他不會原諒你。'],
  ['他寧可走路，也不願意坐計程車。', '他寧可走路，就不願意坐計程車。', '他與其走路，也不願意坐計程車。', '他既然走路，也不願意坐計程車。'],
  ['他之所以遲到，是因為路上塞車。', '他所以之遲到，是因為路上塞車。', '他之所以遲到，是所以路上塞車。', '他因為遲到，是之所以路上塞車。']],
 O: [
  ['Aunque me lo regales, no lo quiero.|Even if you give it to me, I don\'t want it.', ['就算', '你', '送我', '我', '也', '不要'], ['就算你送我我也不要', '你就算送我我也不要', '我就算你送我也不要']],
  ['Nadie sabe mejor que él cómo resolver este problema.|Nobody knows better than him how to solve this problem.', ['沒有人', '比', '他', '更清楚', '怎麼解決', '這個問題'], ['沒有人比他更清楚怎麼解決這個問題', '沒有人比他更清楚這個問題怎麼解決', '這個問題沒有人比他更清楚怎麼解決', '怎麼解決這個問題沒有人比他更清楚', '這個問題怎麼解決沒有人比他更清楚']],
  ['El profesor me hizo leer el texto tres veces.|The teacher made me read the text three times.', ['老師', '讓我', '把課文', '念了', '三遍'], ['老師讓我把課文念了三遍', '老師把課文讓我念了三遍']]],
 R: [
  { t: '現在很多公司開始實行彈性上班制度，員工可以自己安排上下班的時間。這種做法看起來很靈活，不過也有人批評，認為界線變得模糊，下班以後還是會被要求回覆訊息。與其說是自由，不如說是另一種形式的控制。', q: [
   ['Según los críticos, ¿cuál es el problema?|According to critics, what is the problem?', 'El trabajo invade el tiempo libre.|Work invades free time.', 'Los empleados rinden mucho menos.|Employees get far less done.', 'La empresa decide todos los horarios.|The company sets every schedule.', 'Nadie contesta los mensajes a tiempo.|Nobody answers messages on time.'],
   ['¿Qué actitud muestra la última frase?|What attitude does the last sentence show?', 'Duda de que exista verdadera libertad.|Doubts that there is real freedom.', 'Celebra que haya más libertad que antes.|Is glad there is more freedom than before.', 'Critica que haya demasiada libertad.|Criticizes too much freedom.', 'Pide que las empresas controlen más.|Asks companies to control more.']] },
  { t: '很多人以為節省就是不花錢，其實不然。真正的節省，是把錢花在值得的地方，避免不必要的浪費。比如，與其買很多便宜卻很快就壞的東西，不如買一件品質好、能用很久的。', q: [
   ['Según el autor, ¿qué compra sería un buen ahorro?|According to the author, which purchase would be real saving?', 'unos zapatos caros que duran años|expensive shoes that last for years', 'tres pares de zapatos muy baratos|three pairs of very cheap shoes', 'unos zapatos de moda en rebajas|a pair of fashionable shoes bought on sale', 'ningún par, aunque los necesites|no pair, even if you need them'],
   ['¿Qué idea común corrige el texto?|What common idea does the text correct?', 'que ahorrar es no gastar|that saving means not spending', 'que lo barato dura poco|that cheap things don\'t last', 'que la calidad es importante|that quality matters', 'que hay que evitar el desperdicio|that waste should be avoided']] }] },
6: { name: 'C1',
 V: [
  ['敷衍', 'cumplir sin ningún interés|to go through the motions', 'mentir sin ninguna vergüenza|to lie shamelessly', 'ayudar sin pedir nada|to help asking nothing in return', 'hablar sin parar|to talk nonstop'],
  ['挑剔', 'quisquilloso|picky', 'provocador|provocative', 'travieso|mischievous', 'privilegiado|privileged'],
  ['縱容', 'consentir demasiado|to overindulge', 'exigir demasiado|to demand too much', 'confiar demasiado|to trust too much', 'ocupar demasiado espacio|to take up too much space'],
  ['衝動', 'impulsivo|impulsive', 'conmovido|moved, touched', 'conflictivo|quarrelsome', 'enérgico|energetic'],
  ['固執', 'terco|stubborn', 'sólido|solid', 'estricto|strict', 'puntual|punctual'],
  ['拖延', 'aplazar (una tarea)|to put off (a task)', 'arrastrar (un mueble)|to drag (furniture)', 'repartir (un trabajo)|to share out (work)', 'ampliar (una casa)|to extend (a house)'],
  ['趨勢', 'tendencia|trend', 'ventaja|advantage', 'postura|posture', 'poder, autoridad|power, authority'],
  ['尷尬', 'que da vergüenza|embarrassing', 'que da miedo|frightening', 'que da lástima|pitiful', 'que da envidia|enviable'],
  ['推測', 'suponer, deducir|to infer', 'recomendar, sugerir|to recommend', 'promover, difundir|to promote', 'rechazar, declinar|to decline'],
  ['體諒', 'ponerse en el lugar del otro|to be understanding of others', 'pedir perdón al otro|to ask someone\'s forgiveness', 'cuidar la propia salud|to look after one\'s own health', 'dar ánimos antes de un examen|to cheer someone on before an exam']],
 G: [
  ['＿＿報名的人，都可以參加抽獎。', '凡是', '即使', '既然', '儘管'],
  ['他的想法＿＿有道理，做起來卻不容易。', '固然', '何必', '難免', '未免'],
  ['聽到這個消息，他＿＿流下了眼淚。', '不禁', '不妨', '不料', '不愧'],
  ['你既然有興趣，＿＿親自去試試看。', '不妨', '不禁', '不料', '不愧']],
 C: [
  ['這門課以會話為主，以語法為輔。', '這門課為會話以主，為語法以輔。', '這門課以會話主為，以語法輔為。', '這門課為主以會話，為輔以語法。'],
  ['與其說他聰明，不如說他很努力。', '與其說他聰明，寧可說他很努力。', '不如說他聰明，與其說他很努力。', '寧可說他聰明，不如說他很努力。'],
  ['這部電影深受年輕人的喜愛。', '這部電影深受喜愛的年輕人。', '這部電影被深受年輕人喜愛。', '這部電影年輕人的深受喜愛。']],
 O: [
  ['No es que no quiera ayudarte, sino que de verdad no puedo.|It\'s not that I don\'t want to help you; I really can\'t.', ['我', '並不是', '不想', '幫你', '而是', '真的', '沒辦法'], ['我並不是不想幫你而是真的沒辦法', '並不是我不想幫你而是真的沒辦法', '並不是不想幫你而是我真的沒辦法']],
  ['Por muy ocupado que esté, siempre saca tiempo para leer.|However busy he is, he always makes time to read.', ['他', '再忙', '也會', '抽出', '時間', '看書'], ['他再忙也會抽出時間看書', '再忙他也會抽出時間看書']],
  ['Lo que dijo no tiene nada que ver con el tema de hoy.|What he said has nothing to do with today\'s topic.', ['他', '說的話', '跟', '今天的主題', '毫無', '關係'], ['他說的話跟今天的主題毫無關係', '今天的主題跟他說的話毫無關係']]],
 R: [
  { t: '近年來，不少年輕人對「躺平」這種生活態度產生了興趣。他們並非不想努力，而是對過度競爭的環境感到疲憊。對他們而言，穩定的生活固然重要，但是如果必須以犧牲健康和時間為代價，未必值得。這種趨勢也引發了社會的廣泛討論。', q: [
   ['¿Cómo explica el texto la actitud de estos jóvenes?|How does the text explain these young people\'s attitude?', 'Están agotados de tanto competir.|They are worn out by competing.', 'No les interesa esforzarse en nada.|They have no interest in making an effort.', 'No encuentran ningún trabajo estable.|They can\'t find any stable job.', 'Tienen problemas de salud graves.|They have serious health problems.'],
   ['¿Qué piensan ellos de una vida estable?|What do they think of a stable life?', 'Importa, pero no a cualquier precio.|It matters, but not at any price.', 'Es lo primero, cueste lo que cueste.|It comes first, whatever the cost.', 'Ha perdido todo su valor hoy en día.|It has lost all its value nowadays.', 'Solo se consigue compitiendo más.|It is only achieved by competing more.']] },
  { t: '語言學家指出，一個人如果長期依賴翻譯軟體，反而容易忽略語言背後的文化脈絡。凡是與文化有關的表達，例如成語或俗語，機器往往只能翻出字面意思，難免失去原有的味道。因此，學習者不應該完全依賴工具，而應該主動接觸真實的語境。', q: [
   ['¿Qué caso ilustra mejor el problema descrito?|Which case best illustrates the problem described?', 'un refrán traducido palabra por palabra|a proverb translated word for word', 'un número mal copiado por el programa|a number miscopied by the program', 'un texto largo traducido con lentitud|a long text translated slowly', 'un término técnico sin equivalente|a technical term with no equivalent'],
   ['¿Con qué consejo estaría de acuerdo el lingüista?|Which advice would the linguist agree with?', 'Traduce menos y habla más con nativos.|Translate less and talk more with natives.', 'Borra el traductor y no lo uses jamás.|Delete the translator and never use it.', 'Compara siempre varios traductores.|Always compare several translators.', 'Memoriza primero una lista de refranes.|Memorize a list of proverbs first.']] }] }
};
