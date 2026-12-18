import os
import sqlite3

import plotly.graph_objects as go
from dash import Dash, Input, Output, dcc, html

from build import database, root

app = Dash(__name__, title='Морозы в Москве')
labels = ['Все дни', 'Максимум до −20 °C включительно', 'Максимум выше −20 °C']
app.layout = html.Main([
    html.Small('МОСКВА   /   1–5 ЯНВАРЯ 2024'),
    html.H1('Как менялась температура в начале января?'),
    dcc.RadioItems(labels, labels[0], id='filter'),
    html.Div(id='report')
])

details = 'select day, low, high, spread from mart_day where city = ?'


def temp(value):
    return f'{value:.1f}'.replace('.', ',').replace('-', '−')


def card(title, number):
    return html.Div([title, html.Strong(number)])


@app.callback(Output('report', 'children'), Input('filter', 'value'))
def report(choice):
    where = ''
    args = ['Москва']
    if choice != labels[0]:
        where = ' and cold = ?'
        args.append(int(choice == labels[1]))

    with sqlite3.connect(database) as db:
        days = db.execute(details + where + ' order by day', args).fetchall()
        count, low, high, total = db.execute('''
            select sum(days), min(lowest), max(highest), sum(spread_sum)
            from mart_group where city = ?''' + where, args).fetchone()

    if not days:
        return html.P('За этот период таких дней нет')

    cards = html.Section([
        card('Дней в выборке', count),
        card('Минимум', temp(low) + ' °C'),
        card('Максимум', temp(high) + ' °C'),
        card('Средний перепад за сутки', temp(total / count) + ' °C')
    ])

    chart = go.Figure()
    for i, title, color in [(1, 'Минимум', '#285ac4'), (2, 'Максимум', '#bf492a')]:
        chart.add_scatter(x=[int(d[0][-2:]) for d in days], y=[d[i] for d in days],
                          name=title, mode='markers+text', marker=dict(size=12, color=color),
                          text=[temp(d[i]) for d in days], textfont=dict(color=color, size=15),
                          textposition='top center' if i == 2 else 'bottom center')
    for day, minimum, maximum, spread in days:
        x = int(day[-2:])
        chart.add_shape(type='line', x0=x, x1=x, y0=minimum, y1=maximum,
                        line=dict(color='#cdd9e7', width=6), layer='below')
    chart.add_hline(y=-20, line_dash='dot', line_color='#abbcd0', layer='below')
    chart.update_layout(template='plotly_white', height=330, margin=dict(l=45,r=14,t=10,b=35),
                        font=dict(family='Arial', size=14), legend=dict(orientation='h', y=1.03),
                        xaxis=dict(range=[0.5, 5.5], dtick=1, ticksuffix=' янв', showgrid=False),
                        yaxis=dict(range=[-31,-5], dtick=5, gridcolor='#edf1f6'))

    body = []
    for day, minimum, maximum, spread in days:
        values = [day[-2:] + ' янв', temp(minimum), temp(maximum), temp(spread)]
        body.append(html.Tr([html.Td(v) for v in values]))
    header = html.Tr([html.Th(v) for v in ['День', 'Мин', 'Макс', 'Перепад']])
    return [cards, html.Article([
        html.Div([html.H2('Температура за сутки, °C'),
                  dcc.Graph(figure=chart, style=dict(height='330px'), config=dict(displayModeBar=False, staticPlot=True)),
                  html.P('Пунктир отмечает −20 °C')]),
        html.Div([html.H2('По дням, °C'), html.Table([html.Thead(header), html.Tbody(body)]),
                  html.P('Перепад за сутки равен разнице между максимумом и минимумом')])
    ]), html.Footer('Open-Meteo  /  ERA5     ·     Учебная выборка ДЗ2 с поправкой за 3 января')]


if __name__ == '__main__':
    port = 8050
    if (root / '.env').exists():
        port = (root / '.env').read_text(encoding='utf-8-sig').strip().split('=')[-1]
    app.run(port=int(os.getenv('DASH_PORT', port)))



