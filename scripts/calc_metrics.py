# -*- coding: utf-8 -*-
"""
Расчёт метрик и проверка гипотез H1–H6.
Вход:  ../data/updated_dataset.csv
Выход: ../output/metrics_summary.json (печатать также в консоль)

Запуск: python calc_metrics.py
"""
import pandas as pd, numpy as np, ast, os, json

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data", "updated_dataset.csv")
OUT = os.path.join(BASE, "output", "metrics_summary.json")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

df = pd.read_csv(DATA)
df['price'] = pd.to_numeric(df['price'], errors='coerce')
df['rating'] = pd.to_numeric(df['user/seller_score/rating_average'], errors='coerce')
df['followers'] = pd.to_numeric(df['follower_count'], errors='coerce')
df['cat_path_size'] = pd.to_numeric(df['category_path_size'], errors='coerce')

# Признаки заполненности
df['has_hashtags'] = df['hashtags'].notna() & (df['hashtags'].astype(str).str.strip() != '') & (df['hashtags'].astype(str) != '[]')
df['has_color'] = df['color'].notna() & (df['color'].astype(str).str.strip() != '')
df['has_catpath'] = df['cat_path_size'].fillna(0) > 1
df['has_title'] = df['title'].notna() & (df['title'].astype(str).str.strip() != '')
df['has_image'] = df['image_path'].notna() & (df['image_path'].astype(str).str.strip() != '')
df['completeness'] = df[['has_hashtags','has_color','has_catpath','has_title','has_image']].mean(axis=1)

def has_drop(x):
    if pd.isna(x): return False
    s = str(x).strip()
    if s in ('', '[]', 'nan'): return False
    try:
        v = ast.literal_eval(s)
        if isinstance(v, list):
            nums = [float(i) for i in v if i is not None and str(i) != 'nan' and not (isinstance(i, float) and np.isnan(i))]
            return len(nums) >= 2 and nums[-1] < nums[0]
    except Exception:
        pass
    return False

df['has_price_drop'] = df['price_drops'].apply(has_drop)
df['makeoffer'] = df['makeoffer'].astype(str).str.lower().isin(['true','1','t','yes'])

res = {}
res['n'] = int(len(df))
res['brands'] = int(df['brand'].nunique())
res['locations'] = int(df['location'].nunique())
res['price_median'] = float(df['price'].median())
res['price_mean'] = float(df['price'].mean())
res['price_min'] = float(df['price'].min())
res['price_max'] = float(df['price'].max())
res['drop_share_pct'] = float(df['has_price_drop'].mean() * 100)
res['makeoffer_share_pct'] = float(df['makeoffer'].mean() * 100)

# H1
df['comp_bin'] = pd.qcut(df['completeness'], q=3, duplicates='drop')
h1 = df.groupby('comp_bin', observed=True).agg(med_price=('price','median'), n=('price','count')).reset_index()
h1['comp_bin'] = h1['comp_bin'].astype(str)
res['H1_completeness'] = h1.to_dict(orient='records')
res['H1_corr_completeness_price'] = float(df[['completeness','price']].corr().iloc[0,1])

# H2
brand_med = df.groupby('brand')['price'].transform('median')
df['overpriced'] = df['price'] > 1.5 * brand_med
res['H2_overpriced_drop_rate_pct'] = float(df[df['overpriced']]['has_price_drop'].mean() * 100)
res['H2_fair_drop_rate_pct'] = float(df[~df['overpriced']]['has_price_drop'].mean() * 100)
res['H2_overpriced_median_price'] = float(df[df['overpriced']]['price'].median())
res['H2_fair_median_price'] = float(df[~df['overpriced']]['price'].median())

# H3
df['rating_q'] = pd.qcut(df['rating'].fillna(df['rating'].median()), q=4, duplicates='drop')
h3 = df.groupby('rating_q', observed=True).agg(med_price=('price','median'), n=('price','count'), mean_rating=('rating','mean')).reset_index()
h3['rating_q'] = h3['rating_q'].astype(str)
res['H3_rating_quartiles'] = h3.to_dict(orient='records')
# normalized
def norm_price(g):
    med = g['price'].median()
    g = g.copy()
    g['norm'] = g['price'] / med if med else np.nan
    return g
dfn = df.groupby(['brand','condition'], group_keys=False).apply(norm_price)
top20 = dfn['rating'].quantile(0.8)
res['H3_norm_top20_median'] = float(dfn[dfn['rating'] >= top20]['norm'].median())
res['H3_norm_rest_median'] = float(dfn[dfn['rating'] < top20]['norm'].median())

# H4
cond_order = ['is_new','is_gently_used','is_used','is_worn']
h4 = df.groupby('condition').agg(med_price=('price','median'), mean_price=('price','mean'), n=('price','count')).reindex(cond_order).reset_index()
res['H4_condition'] = h4.to_dict(orient='records')

# H5
df['high_rating'] = df['rating'] >= df['rating'].median()
df['high_followers'] = df['followers'] >= df['followers'].median()
df['seller_segment'] = np.where(df['high_rating'] & df['high_followers'], 'High rating + followers',
                        np.where(df['high_rating'] & ~df['high_followers'], 'High rating only',
                        np.where(~df['high_rating'] & df['high_followers'], 'High followers only', 'Low rating + followers')))
h5 = df.groupby('seller_segment').agg(med_price=('price','median'), n=('price','count'),
                                      drop_rate=('has_price_drop','mean'), makeoffer_rate=('makeoffer','mean')).reset_index()
h5['drop_rate'] = (h5['drop_rate'] * 100).round(3)
h5['makeoffer_rate'] = (h5['makeoffer_rate'] * 100).round(3)
res['H5_seller_segment'] = h5.to_dict(orient='records')

# H6
h6 = df.groupby('location').agg(med_price=('price','median'), n=('price','count')).reset_index().sort_values('med_price', ascending=False)
res['H6_location'] = h6.to_dict(orient='records')
brand_cv = df.groupby('brand')['price'].agg(['mean','std','median','count']).reset_index()
brand_cv['cv_pct'] = (brand_cv['std'] / brand_cv['mean'] * 100).round(2)
res['brand_cv'] = brand_cv.sort_values('cv_pct', ascending=False).to_dict(orient='records')
res['brand_median_range_pct'] = float((df.groupby('brand')['price'].median().max() - df.groupby('brand')['price'].median().min()) / df.groupby('brand')['price'].median().min() * 100)
res['location_median_range_pct'] = float((df.groupby('location')['price'].median().max() - df.groupby('location')['price'].median().min()) / df.groupby('location')['price'].median().min() * 100)

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=2, default=str)

print(json.dumps(res, ensure_ascii=False, indent=2, default=str))
print('\nSaved:', OUT)
