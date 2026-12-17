# -*- coding: utf-8 -*-
"""
Сборка интерактивного дашборда (dashboard.html) для курсовой работы:
«Анализ объявлений Авито с помощью методов Big Data».

Вход:  ../data/updated_dataset.csv
Выход: ../output/dashboard.html, ../output/enriched.csv

Запуск:
    pip install -r ../requirements.txt
    python build_dashboard.py
"""
import pandas as pd, numpy as np, ast, os
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data", "updated_dataset.csv")
OUT_DIR = os.path.join(BASE, "output")
os.makedirs(OUT_DIR, exist_ok=True)

df = pd.read_csv(DATA)
df['price'] = pd.to_numeric(df['price'], errors='coerce')
df['rating'] = pd.to_numeric(df['user/seller_score/rating_average'], errors='coerce')
df['followers'] = pd.to_numeric(df['follower_count'], errors='coerce')
df['cat_path_size'] = pd.to_numeric(df['category_path_size'], errors='coerce')

# Индекс заполненности
has_hashtags = df['hashtags'].notna() & (df['hashtags'].astype(str).str.strip() != '') & (df['hashtags'].astype(str) != '[]')
has_color = df['color'].notna() & (df['color'].astype(str).str.strip() != '')
has_catpath = df['cat_path_size'].fillna(0) > 1
has_title = df['title'].notna() & (df['title'].astype(str).str.strip() != '')
has_image = df['image_path'].notna() & (df['image_path'].astype(str).str.strip() != '')
df['completeness'] = (pd.concat([has_hashtags, has_color, has_catpath, has_title, has_image], axis=1).mean(axis=1) * 100).round(1)

# Факт снижения цены
def has_drop(x):
    if pd.isna(x):
        return False
    s = str(x).strip()
    if s in ('', '[]', 'nan'):
        return False
    try:
        v = ast.literal_eval(s)
        if isinstance(v, list):
            nums = [float(i) for i in v if i is not None and str(i) != 'nan' and not (isinstance(i, float) and np.isnan(i))]
            return len(nums) >= 2 and nums[-1] < nums[0]
    except Exception:
        pass
    return False

df['has_price_drop'] = df['price_drops'].apply(has_drop)
df['makeoffer'] = df['makeoffer'].astype(str).str.lower().isin(['true', '1', 't', 'yes'])

cond_map = {'is_new': 'Новое', 'is_gently_used': 'Почти новое', 'is_used': 'Б/у', 'is_worn': 'Ношеное'}
df['condition_ru'] = df['condition'].map(cond_map).fillna(df['condition'])

brand_med = df.groupby('brand')['price'].transform('median')
df['overpriced'] = df['price'] > 1.5 * brand_med
df['high_rating'] = df['rating'] >= df['rating'].median()
df['high_followers'] = df['followers'] >= df['followers'].median()
df['seller_segment'] = np.where(
    df['high_rating'] & df['high_followers'], 'Высокий рейтинг + аудитория',
    np.where(df['high_rating'] & ~df['high_followers'], 'Только высокий рейтинг',
    np.where(~df['high_rating'] & df['high_followers'], 'Только большая аудитория', 'Низкий рейтинг + аудитория')))

order = ['Новое', 'Почти новое', 'Б/у', 'Ношеное']
figs = []

# 1. Медианная цена по брендам и состоянию
d1 = df.groupby(['brand', 'condition_ru'])['price'].median().reset_index()
fig1 = px.bar(d1, x='brand', y='price', color='condition_ru', barmode='group',
              category_orders={'condition_ru': order},
              labels={'brand': 'Бренд', 'price': 'Медианная цена, $', 'condition_ru': 'Состояние'},
              title='Медианная цена по брендам и состоянию товара', color_discrete_sequence=px.colors.qualitative.Set2)
fig1.update_layout(template='plotly_white')
figs.append(fig1)

# 2. H1: Заполненность
bins = [0, 60, 80, 101]
labels_bin = ['Низкая (0-60%)', 'Средняя (60-80%)', 'Высокая (80-100%)']
df['comp_bin'] = pd.cut(df['completeness'], bins=bins, labels=labels_bin, include_lowest=True)
d2 = df.groupby('comp_bin', observed=True).agg(med_price=('price', 'median'), mean_price=('price', 'mean'), n=('price', 'count')).reset_index()
fig2 = px.bar(d2, x='comp_bin', y='med_price', text='n',
              labels={'comp_bin': 'Индекс заполненности объявления', 'med_price': 'Медианная цена, $'},
              title='H1: Заполненность объявления и медианная цена', color_discrete_sequence=['#4C78A8'])
fig2.update_traces(texttemplate='n=%{text}', textposition='outside')
fig2.update_layout(template='plotly_white')
figs.append(fig2)

# 3. H2: Переоценка
d3 = pd.DataFrame({
    'Группа': ['Переоценённые\n(>1.5× медианы бренда)', 'Остальные объявления'],
    'Доля со снижением цены, %': [df[df['overpriced']]['has_price_drop'].mean() * 100, df[~df['overpriced']]['has_price_drop'].mean() * 100],
    'Медианная цена, $': [df[df['overpriced']]['price'].median(), df[~df['overpriced']]['price'].median()]
})
fig3 = make_subplots(specs=[[{"secondary_y": True}]])
fig3.add_trace(go.Bar(name='Доля со снижением цены, %', x=d3['Группа'], y=d3['Доля со снижением цены, %'], marker_color='#E45756'), secondary_y=False)
fig3.add_trace(go.Bar(name='Медианная цена, $', x=d3['Группа'], y=d3['Медианная цена, $'], marker_color='#72B7B2'), secondary_y=True)
fig3.update_layout(title_text='H2: Переоценённые объявления и снижение цены', template='plotly_white', barmode='group')
fig3.update_yaxes(title_text='Доля со снижением цены, %', secondary_y=False)
fig3.update_yaxes(title_text='Медианная цена, $', secondary_y=True)
figs.append(fig3)

# 4. H3: Рейтинг
df['rating_bin'] = pd.qcut(df['rating'].fillna(df['rating'].median()), q=4, duplicates='drop')
d4 = df.groupby('rating_bin', observed=True).agg(med_price=('price', 'median'), n=('price', 'count')).reset_index()
d4['rating_bin'] = d4['rating_bin'].astype(str)
fig4 = px.bar(d4, x='rating_bin', y='med_price', text='n',
              labels={'rating_bin': 'Квартиль рейтинга продавца', 'med_price': 'Медианная цена, $'},
              title='H3: Рейтинг продавца и медианная цена', color_discrete_sequence=['#59A14F'])
fig4.update_traces(texttemplate='n=%{text}', textposition='outside')
fig4.update_layout(template='plotly_white')
figs.append(fig4)

# 5. H4: Состояние
d5 = df.groupby('condition_ru').agg(med_price=('price', 'median'), n=('price', 'count')).reindex(order).reset_index()
fig5 = px.bar(d5, x='condition_ru', y='med_price', text='n', color='condition_ru', category_orders={'condition_ru': order},
              labels={'condition_ru': 'Состояние', 'med_price': 'Медианная цена, $'},
              title='H4: Состояние товара и медианная цена', color_discrete_sequence=px.colors.qualitative.Set2)
fig5.update_traces(texttemplate='n=%{text}', textposition='outside')
fig5.update_layout(template='plotly_white', showlegend=False)
figs.append(fig5)

# 6. H5: Сегмент продавца
d6 = df.groupby('seller_segment').agg(med_price=('price', 'median'), drop_rate=('has_price_drop', 'mean'), makeoffer_rate=('makeoffer', 'mean'), n=('price', 'count')).reset_index()
d6['drop_rate'] = d6['drop_rate'] * 100
d6['makeoffer_rate'] = d6['makeoffer_rate'] * 100
fig6 = make_subplots(specs=[[{"secondary_y": True}]])
fig6.add_trace(go.Bar(name='Медианная цена, $', x=d6['seller_segment'], y=d6['med_price'], marker_color='#4C78A8'), secondary_y=False)
fig6.add_trace(go.Scatter(name='Доля со снижением цены, %', x=d6['seller_segment'], y=d6['drop_rate'], mode='lines+markers', marker_color='#E45756'), secondary_y=True)
fig6.add_trace(go.Scatter(name='Доля с торгом (makeoffer), %', x=d6['seller_segment'], y=d6['makeoffer_rate'], mode='lines+markers', marker_color='#F58518'), secondary_y=True)
fig6.update_layout(title_text='H5: Сегмент продавца — цена, снижение цены и торг', template='plotly_white')
fig6.update_yaxes(title_text='Медианная цена, $', secondary_y=False)
fig6.update_yaxes(title_text='Доля, %', secondary_y=True)
figs.append(fig6)

# 7. H6: География
d7 = df.groupby('location').agg(med_price=('price', 'median'), n=('price', 'count')).sort_values('med_price', ascending=False).reset_index()
fig7 = px.bar(d7, x='location', y='med_price', text='n',
              labels={'location': 'Регион', 'med_price': 'Медианная цена, $'},
              title='H6: География продавца и медианная цена', color_discrete_sequence=['#B279A2'])
fig7.update_traces(texttemplate='n=%{text}', textposition='outside')
fig7.update_layout(template='plotly_white')
figs.append(fig7)

# 8. H6: Гео-индекс
loc_med = df.groupby(['location', 'brand'])['price'].median().reset_index()
overall_brand_med = df.groupby('brand')['price'].median()
loc_med['brand_med'] = loc_med['brand'].map(overall_brand_med)
loc_med['geo_index'] = (loc_med['price'] / loc_med['brand_med'] * 100).round(1)
pivot = loc_med.pivot(index='location', columns='brand', values='geo_index')
fig8 = px.imshow(pivot, text_auto=True, aspect='auto', color_continuous_scale='RdYlGn',
                 labels=dict(x='Бренд', y='Регион', color='Индекс цены (%)'),
                 title='H6: Географический индекс цен (медиана региона / медиана бренда, %)')
fig8.update_layout(template='plotly_white')
figs.append(fig8)

# 9. CV по брендам
brand_cv = df.groupby('brand')['price'].agg(['mean', 'std', 'median', 'count']).reset_index()
brand_cv['cv'] = (brand_cv['std'] / brand_cv['mean'] * 100).round(1)
fig9 = px.bar(brand_cv.sort_values('cv', ascending=False), x='brand', y='cv', text='cv',
              labels={'brand': 'Бренд', 'cv': 'Коэффициент вариации, %'},
              title='Разброс цен внутри бренда (коэффициент вариации)', color_discrete_sequence=['#76B7B2'])
fig9.update_traces(texttemplate='%{text}%', textposition='outside')
fig9.update_layout(template='plotly_white')
figs.append(fig9)

# HTML сборка
n = len(df)
cards = f"""
<div class='kpis'>
  <div class='kpi'><div class='v'>{n}</div><div class='l'>Объявлений в датасете</div></div>
  <div class='kpi'><div class='v'>{df['brand'].nunique()}</div><div class='l'>Брендов</div></div>
  <div class='kpi'><div class='v'>${df['price'].median():.0f}</div><div class='l'>Медианная цена</div></div>
  <div class='kpi'><div class='v'>{df['makeoffer'].mean()*100:.1f}%</div><div class='l'>Доля с торгом (makeoffer)</div></div>
  <div class='kpi'><div class='v'>{df['has_price_drop'].mean()*100:.2f}%</div><div class='l'>Доля со снижением цены</div></div>
</div>
"""

body = ''
for i, f in enumerate(figs):
    body += f.to_html(full_html=False, include_plotlyjs='cdn' if i == 0 else False, default_width='100%', default_height='520px')
    body += '<hr/>'

html = f"""<!doctype html>
<html lang='ru'>
<head>
<meta charset='utf-8'/>
<meta name='viewport' content='width=device-width,initial-scale=1'/>
<title>Дашборд: Анализ объявлений (Big Data)</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f6f7fb;color:#222;}}
header{{background:#1f3a5f;color:#fff;padding:28px 32px;}}
header h1{{margin:0 0 6px 0;font-size:28px;}}
header p{{margin:0;opacity:.9;}}
.container{{max-width:1400px;margin:0 auto;padding:20px;}}
.kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin:10px 0 24px;}}
.kpi{{background:#fff;border-radius:10px;padding:18px;box-shadow:0 1px 4px rgba(0,0,0,.08);}}
.kpi .v{{font-size:28px;font-weight:700;color:#1f3a5f;}}
.kpi .l{{font-size:13px;color:#666;margin-top:4px;}}
.note{{background:#fff;border-left:4px solid #1f3a5f;padding:14px 18px;margin:0 0 20px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.06);}}
hr{{border:none;border-top:1px solid #e3e6ee;margin:18px 0;}}
footer{{padding:20px 32px;color:#666;font-size:13px;}}
@media(max-width:900px){{.kpis{{grid-template-columns:repeat(2,1fr);}}}}
</style>
</head>
<body>
<header>
  <h1>Анализ объявлений онлайн-площадки с помощью методов Big Data</h1>
  <p>Дашборд по датасету Branded Bottoms Resale Dataset (Kaggle) | 5 440 объявлений, 6 брендов, 7 регионов</p>
</header>
<div class='container'>
  {cards}
  <div class='note'><b>Назначение:</b> дашборд позволяет проверить гипотезы о влиянии заполненности объявления, состояния товара, рейтинга/аудитории продавца и географии на цену, а также выявить признаки переоценки (снижение цены). Фильтрация и детализация доступны через интерактивные элементы Plotly (легенда, hover, zoom).</div>
  {body}
</div>
<footer>Источник данных: Kaggle — Branded Bottoms Resale Dataset. Инструмент: Python (pandas, Plotly).</footer>
</body>
</html>"""

out_path = os.path.join(OUT_DIR, "dashboard.html")
with open(out_path, 'w', encoding='utf-8') as f:
    f.write(html)

# save enriched data
df.to_csv(os.path.join(OUT_DIR, "enriched.csv"), index=False)
print('Dashboard saved:', out_path)
print('Enriched data saved:', os.path.join(OUT_DIR, "enriched.csv"))
