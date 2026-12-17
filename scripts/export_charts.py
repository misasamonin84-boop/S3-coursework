import pandas as pd, numpy as np, json, ast, sys, os
sys.stdout.reconfigure(encoding='utf-8')
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import plotly.io as pio

df=pd.read_csv(r"os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data','updated_dataset.csv')")
df['price']=pd.to_numeric(df['price'],errors='coerce')
df['rating']=pd.to_numeric(df['user/seller_score/rating_average'],errors='coerce')
df['followers']=pd.to_numeric(df['follower_count'],errors='coerce')
df['cat_path_size']=pd.to_numeric(df['category_path_size'],errors='coerce')
df['has_hashtags']=df['hashtags'].notna() & (df['hashtags'].astype(str).str.strip()!='') & (df['hashtags'].astype(str)!='[]')
df['has_color']=df['color'].notna() & (df['color'].astype(str).str.strip()!='')
df['has_catpath']=df['cat_path_size'].fillna(0)>1
df['has_title']=df['title'].notna() & (df['title'].astype(str).str.strip()!='')
df['has_image']=df['image_path'].notna() & (df['image_path'].astype(str).str.strip()!='')
df['completeness']=(df[['has_hashtags','has_color','has_catpath','has_title','has_image']].mean(axis=1)*100).round(1)

def has_drop(x):
    if pd.isna(x): return False
    s=str(x).strip()
    if s in ('','[]','nan'): return False
    try:
        v=ast.literal_eval(s)
        if isinstance(v,list):
            nums=[float(i) for i in v if i is not None and str(i)!='nan' and not (isinstance(i,float) and np.isnan(i))]
            return len(nums)>=2 and nums[-1] < nums[0]
    except: pass
    return False
df['has_price_drop']=df['price_drops'].apply(has_drop)
df['makeoffer']=df['makeoffer'].astype(str).str.lower().isin(['true','1','t','yes'])
cond_map={'is_new':'Новое','is_gently_used':'Почти новое','is_used':'Б/у','is_worn':'Ношеное'}
df['condition_ru']=df['condition'].map(cond_map).fillna(df['condition'])
brand_med=df.groupby('brand')['price'].transform('median')
df['overpriced']=df['price']>1.5*brand_med
df['high_rating']=df['rating']>=df['rating'].median()
df['high_followers']=df['followers']>=df['followers'].median()
df['seller_segment']=np.where(df['high_rating']&df['high_followers'],'Высокий рейтинг + аудитория',
                    np.where(df['high_rating']&~df['high_followers'],'Только высокий рейтинг',
                    np.where(~df['high_rating']&df['high_followers'],'Только большая аудитория','Низкий рейтинг + аудитория')))

out_dir=r"os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output','dashboard_assets')"
os.makedirs(out_dir, exist_ok=True)

# Chart 1: median price by brand and condition
order=['Новое','Почти новое','Б/у','Ношеное']
d1=df.groupby(['brand','condition_ru'])['price'].median().reset_index()
fig1=px.bar(d1,x='brand',y='price',color='condition_ru',barmode='group',
    category_orders={'condition_ru':order},
    labels={'brand':'Бренд','price':'Медианная цена, $','condition_ru':'Состояние'},
    title='Медианная цена по брендам и состоянию товара', color_discrete_sequence=px.colors.qualitative.Set2)
fig1.update_layout(template='plotly_white', legend_title_text='Состояние')
fig1.write_image(os.path.join(out_dir,'chart1_brand_condition.png'),width=1100,height=520,scale=2)
fig1.write_html(os.path.join(out_dir,'chart1.html'),include_plotlyjs='cdn')

# Chart 2: completeness vs price
bins=[0,60,80,101]
labels_bin=['Низкая (0-60%)','Средняя (60-80%)','Высокая (80-100%)']
df['comp_bin']=pd.cut(df['completeness'],bins=bins,labels=labels_bin,include_lowest=True)
d2=df.groupby('comp_bin',observed=True).agg(med_price=('price','median'),mean_price=('price','mean'),n=('price','count')).reset_index()
fig2=px.bar(d2,x='comp_bin',y='med_price',text='n',
    labels={'comp_bin':'Индекс заполненности объявления','med_price':'Медианная цена, $'},
    title='H1: Заполненность объявления и медианная цена', color_discrete_sequence=['#4C78A8'])
fig2.update_traces(texttemplate='n=%{text}', textposition='outside')
fig2.update_layout(template='plotly_white')
fig2.write_image(os.path.join(out_dir,'chart2_completeness.png'),width=900,height=500,scale=2)

# Chart 3: price drops / overpriced
d3=pd.DataFrame({
    'Группа':['Переоценённые (>1.5× медианы бренда)','Остальные объявления'],
    'Доля со снижением цены, %':[df[df['overpriced']]['has_price_drop'].mean()*100, df[~df['overpriced']]['has_price_drop'].mean()*100],
    'Медианная цена, $':[df[df['overpriced']]['price'].median(), df[~df['overpriced']]['price'].median()]
})
fig3=make_subplots(specs=[[{"secondary_y": True}]])
fig3.add_trace(go.Bar(name='Доля со снижением цены, %', x=d3['Группа'], y=d3['Доля со снижением цены, %'], marker_color='#E45756'), secondary_y=False)
fig3.add_trace(go.Bar(name='Медианная цена, $', x=d3['Группа'], y=d3['Медианная цена, $'], marker_color='#72B7B2'), secondary_y=True)
fig3.update_layout(title_text='H2: Переоценённые объявления и снижение цены', template='plotly_white', barmode='group')
fig3.update_yaxes(title_text='Доля со снижением цены, %', secondary_y=False)
fig3.update_yaxes(title_text='Медианная цена, $', secondary_y=True)
fig3.write_image(os.path.join(out_dir,'chart3_overpriced.png'),width=1000,height=500,scale=2)

# Chart 4: rating premium
df['rating_bin']=pd.qcut(df['rating'].fillna(df['rating'].median()), q=4, duplicates='drop')
d4=df.groupby('rating_bin',observed=True).agg(med_price=('price','median'),n=('price','count'),mean_rating=('rating','mean')).reset_index()
d4['rating_bin']=d4['rating_bin'].astype(str)
fig4=px.bar(d4,x='rating_bin',y='med_price',text='n',
    labels={'rating_bin':'Квартиль рейтинга продавца','med_price':'Медианная цена, $'},
    title='H3: Рейтинг продавца и медианная цена', color_discrete_sequence=['#59A14F'])
fig4.update_traces(texttemplate='n=%{text}', textposition='outside')
fig4.update_layout(template='plotly_white')
fig4.write_image(os.path.join(out_dir,'chart4_rating.png'),width=1000,height=500,scale=2)

# Chart 5: condition
d5=df.groupby('condition_ru').agg(med_price=('price','median'),n=('price','count')).reindex(order).reset_index()
fig5=px.bar(d5,x='condition_ru',y='med_price',text='n',color='condition_ru',
    category_orders={'condition_ru':order},
    labels={'condition_ru':'Состояние','med_price':'Медианная цена, $'},
    title='H4: Состояние товара и медианная цена', color_discrete_sequence=px.colors.qualitative.Set2)
fig5.update_traces(texttemplate='n=%{text}', textposition='outside')
fig5.update_layout(template='plotly_white', showlegend=False)
fig5.write_image(os.path.join(out_dir,'chart5_condition.png'),width=900,height=500,scale=2)

# Chart 6: seller segment
d6=df.groupby('seller_segment').agg(med_price=('price','median'),drop_rate=('has_price_drop','mean'),makeoffer_rate=('makeoffer','mean'),n=('price','count')).reset_index()
d6['drop_rate']=d6['drop_rate']*100
d6['makeoffer_rate']=d6['makeoffer_rate']*100
fig6=make_subplots(specs=[[{"secondary_y": True}]])
fig6.add_trace(go.Bar(name='Медианная цена, $', x=d6['seller_segment'], y=d6['med_price'], marker_color='#4C78A8'), secondary_y=False)
fig6.add_trace(go.Scatter(name='Доля со снижением цены, %', x=d6['seller_segment'], y=d6['drop_rate'], mode='lines+markers', marker_color='#E45756', line=dict(width=3)), secondary_y=True)
fig6.add_trace(go.Scatter(name='Доля с торгом (makeoffer), %', x=d6['seller_segment'], y=d6['makeoffer_rate'], mode='lines+markers', marker_color='#F58518', line=dict(width=3)), secondary_y=True)
fig6.update_layout(title_text='H5: Сегмент продавца — цена, снижение цены и торг', template='plotly_white')
fig6.update_yaxes(title_text='Медианная цена, $', secondary_y=False)
fig6.update_yaxes(title_text='Доля, %', secondary_y=True)
fig6.write_image(os.path.join(out_dir,'chart6_seller_segment.png'),width=1100,height=520,scale=2)

# Chart 7: geo
d7=df.groupby('location').agg(med_price=('price','median'),n=('price','count')).sort_values('med_price',ascending=False).reset_index()
fig7=px.bar(d7,x='location',y='med_price',text='n',
    labels={'location':'Регион','med_price':'Медианная цена, $'},
    title='H6: География продавца и медианная цена', color_discrete_sequence=['#B279A2'])
fig7.update_traces(texttemplate='n=%{text}', textposition='outside')
fig7.update_layout(template='plotly_white')
fig7.write_image(os.path.join(out_dir,'chart7_geo.png'),width=900,height=500,scale=2)

# Chart 8: geo normalized by brand (heatmap)
loc_med=df.groupby(['location','brand'])['price'].median().reset_index()
overall_brand_med=df.groupby('brand')['price'].median()
loc_med['brand_med']=loc_med['brand'].map(overall_brand_med)
loc_med['geo_index']=(loc_med['price']/loc_med['brand_med']*100).round(1)
pivot=loc_med.pivot(index='location',columns='brand',values='geo_index')
fig8=px.imshow(pivot, text_auto=True, aspect='auto', color_continuous_scale='RdYlGn',
    labels=dict(x='Бренд',y='Регион',color='Индекс цены (%)'),
    title='H6: Географический индекс цен (медиана регион/бренд к медиане бренда, %)')
fig8.update_layout(template='plotly_white')
fig8.write_image(os.path.join(out_dir,'chart8_geo_index.png'),width=1100,height=500,scale=2)

# Chart 9: CV by brand
brand_cv=df.groupby('brand')['price'].agg(['mean','std','median','count']).reset_index()
brand_cv['cv']=(brand_cv['std']/brand_cv['mean']*100).round(1)
fig9=px.bar(brand_cv.sort_values('cv',ascending=False),x='brand',y='cv',text='cv',
    labels={'brand':'Бренд','cv':'Коэффициент вариации цены, %'},
    title='Разброс цен внутри бренда (коэффициент вариации)', color_discrete_sequence=['#76B7B2'])
fig9.update_traces(texttemplate='%{text}%', textposition='outside')
fig9.update_layout(template='plotly_white')
fig9.write_image(os.path.join(out_dir,'chart9_cv.png'),width=900,height=500,scale=2)

# Save enriched df for dashboard
df.to_csv(os.path.join(out_dir,'enriched.csv'), index=False)
print('charts saved')
