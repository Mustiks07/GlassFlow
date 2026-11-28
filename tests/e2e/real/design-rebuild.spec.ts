import {expect,test,type Page} from '@playwright/test';
import path from 'node:path';

async function workspace(page:Page,name:string){
 await page.goto('/');await page.request.get('/api/v1/session');
 const demo=await page.request.post('/api/v1/datasets/demo',{headers:{'Idempotency-Key':`design-demo:${Date.now()}:${name}`}});expect(demo.ok(),await demo.text()).toBeTruthy();const source=await demo.json();
 const response=await page.request.post(`/api/v1/datasets/${source.dataset_id}/working-copy`,{data:{name},headers:{'Idempotency-Key':`design:${Date.now()}:${name}`}});expect(response.ok()).toBeTruthy();const copy=await response.json();
 await page.reload();await page.locator('#dataset-select').selectOption(copy.dataset_id);return copy;
}
async function noOverflow(page:Page){expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(1);}
const evidence=(name:string)=>path.resolve(__dirname,`../evidence/design/${name}.png`);

test('first launch uses actual empty data, local fonts, supplied hero and import action',async({page})=>{
 await page.goto('/');await expect(page.getByRole('heading',{name:'С каким набором данных работаем?'})).toBeVisible();
 await page.evaluate(()=>document.fonts.ready);expect(await page.evaluate(()=>document.fonts.check('14px Inter','Стекло ₸'))).toBeTruthy();
 await expect(page.locator('.start-hero')).toBeVisible();expect(await page.locator('.start-hero').evaluate(el=>(el as HTMLImageElement).naturalWidth)).toBeGreaterThan(1000);
 await noOverflow(page);await page.screenshot({path:evidence('first-launch')});
 await page.getByRole('link',{name:'Импорт и наборы данных',exact:true}).click();await expect(page.getByRole('button',{name:'Проверить файлы',exact:true})).toBeVisible();
});

for(const view of [{name:'1366',width:1366,height:768},{name:'1920',width:1920,height:1080},{name:'125pct',width:1093,height:614}]){
 test(`actual nine screens and actionable quote at ${view.name}`,async({page})=>{
  await page.setViewportSize(view);const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));await workspace(page,`Design ${view.name}`);
  await page.getByLabel('Текст запроса',{exact:true}).fill('Стекло 6 мм прозрачное 45 см × 370 мм, 2 штуки, евро-кромка по всем сторонам');
  await page.getByRole('button',{name:'Отправить ассистенту',exact:true}).click();
  await expect(page.locator('.summary-money')).toHaveText('3 976,00 ₸');
  await expect(page.getByRole('button',{name:/^Зарезервировать /})).toHaveCount(0);await expect(page.getByRole('link',{name:'Совместный подбор в корзине',exact:true})).toBeVisible();
  await page.evaluate(()=>scrollTo(0,0));const confirm=page.getByRole('button',{name:/Подтвердить предложение \(рев/});
  await expect(confirm).toBeEnabled();const box=await confirm.boundingBox();expect(box!.y).toBeGreaterThanOrEqual(56);expect(box!.y+box!.height).toBeLessThan(view.height);
  await expect(page.locator('.mode-badge')).toHaveCount(1);await noOverflow(page);await page.screenshot({path:evidence(`${view.name}-request`)});
  await page.getByLabel('Длина',{exact:true}).fill('451');await expect(page.locator('.summary-total')).toContainText('Устарело');await expect(confirm).toHaveCount(0);
  await page.getByRole('link',{name:'Заказы и склад',exact:true}).click();await expect(page.getByRole('button',{name:'Создать лист из подтвержденного расчета'})).toBeDisabled();await expect(page.getByText(/Параметры заявки изменились/)).toBeVisible();await page.getByRole('link',{name:'Заявка',exact:true}).click();await expect(page.locator('.summary-total')).toContainText('Устарело');
  await page.getByRole('button',{name:'Обновить итог',exact:true}).click();await expect(page.locator('.summary-total')).not.toContainText('Устарело');
  await page.getByLabel('Товар каталога',{exact:false}).selectOption({label:'Рифлёное стекло прозрачное 8 мм'});await page.getByRole('button',{name:/Пересчитать \(новая ревизия\)/}).click();
  await expect(page.locator('.summary-money')).toHaveText('Неизвестно');await expect(page.getByRole('button',{name:/Подтвердить предложение \(рев/})).toHaveCount(0);
  await page.screenshot({path:evidence(`${view.name}-unknown`)});
  for(const [route,label] of [['orders','Заказы и склад'],['cutting','Остатки и раскрой'],['sales','Продажа остатков'],['clients','Клиенты'],['managers','Менеджеры'],['economics','Экономика'],['runs','Прогоны и экспорт'],['settings','Настройки']]){
   await page.getByRole('link',{name:label,exact:true}).click();await expect(page).toHaveURL(new RegExp(`#/${route}`));await expect(page.getByRole('main')).toBeVisible();await page.evaluate(()=>scrollTo(0,0));await noOverflow(page);await page.screenshot({path:evidence(`${view.name}-${route}`)});
  }
  expect(errors).toEqual([]);
 });
}

test('keyboard navigation, live queue, legacy links, reduced motion and real SVG validation',async({page})=>{
 const d=await workspace(page,'Design keyboard');await page.keyboard.press('Control+k');const dialog=page.getByRole('dialog',{name:'Найти раздел'});await expect(dialog).toBeVisible();await dialog.getByRole('searchbox').fill('эконом');await dialog.getByRole('link',{name:/Экономика/}).click();await expect(page).toHaveURL(/#\/economics/);await expect(dialog).toHaveCount(0);
 await page.getByRole('button',{name:'Очередь',exact:true}).click();await expect(page.getByRole('dialog',{name:'Очередь действий'})).toBeVisible();await expect(page.getByRole('button',{name:'Обновить очередь'})).toBeVisible();await page.keyboard.press('Escape');await expect(page.getByRole('button',{name:'Очередь',exact:true})).toBeFocused();
 await page.goto('/#/workplace?tab=economics');await expect(page.getByRole('heading',{name:'Экономика',exact:true})).toBeVisible();
 await page.goto('/#/workplace?tab=basket');await expect(page.getByRole('heading',{name:'Заказы и склад',exact:true})).toBeVisible();
 await page.goto('/#/workplace?tab=quality');await expect(page.getByRole('heading',{name:'Проверка ответов',exact:true})).toBeVisible();
 await page.emulateMedia({reducedMotion:'reduce'});expect(await page.evaluate(()=>matchMedia('(prefers-reduced-motion: reduce)').matches)).toBeTruthy();
 const response=await page.request.post('/api/v1/cutting/solve',{data:{dataset_id:d.dataset_id,config:{profile:'quick',time_limit_seconds:3,seed:42,workers:1}},headers:{'Idempotency-Key':`design-scheme:${Date.now()}`}});expect(response.ok(),await response.text()).toBeTruthy();const job=await response.json();await expect.poll(async()=>(await(await page.request.get(`/api/v1/jobs/${job.job_id}`)).json()).state,{timeout:45000}).toBe('completed');const plan=(await(await page.request.get(`/api/v1/jobs/${job.job_id}`)).json()).result;const placed=plan.placements.find((p:{remnant_id:string})=>p.remnant_id!=='NEW');
 await page.getByRole('link',{name:'Остатки и раскрой',exact:true}).click();await page.getByRole('button',{name:`Открыть схему ${placed.remnant_id}`,exact:true}).click();const part=page.getByRole('button',{name:new RegExp(`^Деталь ${placed.part_id},`)});await part.focus();await page.keyboard.press('Enter');await expect(part).toHaveAttribute('aria-pressed','true');
 const table=page.getByRole('region',{name:`Размещения на ${placed.remnant_id}`});await table.getByLabel(`x для ${placed.part_id}`,{exact:true}).fill('2');await table.getByLabel(`x для ${placed.part_id}`,{exact:true}).press('Enter');await page.getByRole('button',{name:'Сохранить и проверить',exact:true}).click();await expect(page.getByText('Сервер: черновик недопустим — активный план не изменен',{exact:true})).toBeVisible();
 await table.getByLabel(`x для ${placed.part_id}`,{exact:true}).fill(String(placed.x_mm));await table.getByLabel(`x для ${placed.part_id}`,{exact:true}).press('Enter');await page.getByRole('button',{name:'Сохранить и проверить',exact:true}).click();await expect(page.getByText('Сервер: черновик допустим',{exact:true})).toBeVisible();await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:evidence('cutting-real-geometry'),fullPage:true});
});

test('basket edits invalidate its total; other actions release and cancel without consumption',async({page})=>{
 await workspace(page,'Design basket actions');
 await page.getByLabel('Товар каталога',{exact:false}).selectOption({label:'Стекло 6 мм прозрачное'});await page.getByLabel('Длина',{exact:true}).fill('100');await page.getByLabel('Ширина',{exact:true}).fill('100');await page.getByRole('textbox',{name:'Количество, шт',exact:true}).fill('2');const quoteResponse=page.waitForResponse(r=>r.url().endsWith('/quotes')&&r.request().method()==='POST');await page.getByRole('button',{name:'Рассчитать',exact:true}).click();const quote=await(await quoteResponse).json();expect(quote.candidate_refs.length).toBeGreaterThanOrEqual(2);expect(quote.candidate_refs[1].remnant_id).toBe(quote.candidate_refs[0].remnant_id);await page.getByRole('list',{name:'Размещения нескольких деталей'}).getByRole('radio').nth(1).check();const selected=quote.candidate_refs[1];await expect(page.locator('.summary-rail figure figcaption')).toContainText(`${selected.remnant_id}:`);await expect(page.locator('.summary-rail figure figcaption')).toContainText(`(${selected.x_mm}, ${selected.y_mm})`);await expect(page.getByRole('button',{name:/^Зарезервировать /})).toHaveCount(0);
 await page.getByRole('link',{name:'Заказы и склад',exact:true}).click();
 await page.getByLabel('Заказчик корзины').fill('DESIGN-BASKET');await page.getByLabel('Позиции заявки, каждая с новой строки').fill('1 шт стекло 6 мм прозрачное 200×100 мм');await page.getByRole('button',{name:'Разобрать все позиции'}).click();await expect(page.getByLabel('Товар позиции 1')).toBeVisible();
 await page.getByLabel('Заметка проверки всех позиций').fill('Проверены параметры тестового заказа, физического расхода нет');await page.getByRole('button',{name:'Проверил строки — рассчитать и подобрать совместно'}).click();const confirm=page.getByRole('button',{name:'Подтвердить всю корзину'});await expect(confirm).toBeEnabled({timeout:45000});
 await page.getByLabel('Количество',{exact:true}).fill('2');await expect(confirm).toBeDisabled();await expect(page.getByText('Требуется пересчёт',{exact:true})).toBeVisible();await page.getByRole('button',{name:'Проверил строки — рассчитать и подобрать совместно'}).click();await expect(confirm).toBeEnabled({timeout:45000});await confirm.click();
 await expect(page.getByRole('region',{name:'Позиции подтверждённой корзины'})).toBeVisible();await page.getByRole('button',{name:'Резерв всей корзины',exact:true}).click();await page.getByText('Другие действия с корзиной',{exact:true}).click();await page.getByRole('button',{name:'Снять весь резерв',exact:true}).click();await expect(page.getByRole('region',{name:'Журнал заказа'}).getByText('Резерв снят',{exact:true})).toBeVisible();
 await page.getByRole('button',{name:'Отменить корзину',exact:true}).click();await expect(page.getByRole('region',{name:'Журнал заказа'}).getByText('Заказ отменён',{exact:true})).toBeVisible();await expect(page.getByText('Фактический расход сохранен. Повторного списания нет.',{exact:true})).toHaveCount(0);await page.evaluate(()=>scrollTo(0,0));await page.screenshot({path:evidence('basket-released-cancelled'),fullPage:true});
});
