name = "传智播客"  # 公司名
stock_price = 19.99  # 当前股价
stock_code = 114514  # 股票代码
stock_price_daily_growth_factor = 1.2  # 股票每日增长系
growth_days = 7  # 增长天数
count = stock_price * stock_price_daily_growth_factor ** growth_days;

print(f"公司：{name},股票代码：{stock_code},当前股价：{stock_price}")

print("每日增长系数是：%.1f ,经过%d天的增长后，"
      "股价达到了：%.2f" % (stock_price_daily_growth_factor,growth_days,count))





