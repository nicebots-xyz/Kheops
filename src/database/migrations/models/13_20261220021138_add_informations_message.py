# SPDX-License-Identifier: MIT
# Copyright: 2024-2026 Communauté Les Frères Poulain, NiceBots.xyz

from tortoise import BaseDBAsyncClient

RUN_IN_TRANSACTION = True


async def upgrade(db: BaseDBAsyncClient) -> str:
    return """
        CREATE TABLE IF NOT EXISTS "informationsmessage" (
    "id" UUID NOT NULL PRIMARY KEY,
    "channel_id" BIGINT,
    "message_id" BIGINT,
    "sections" JSONB NOT NULL,
    "texts" JSONB NOT NULL,
    "updated_at" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "guild_id" BIGINT NOT NULL UNIQUE REFERENCES "guild" ("id") ON DELETE CASCADE
);
COMMENT ON COLUMN "informationsmessage"."sections" IS '`InformationsSection` values shown in the message.';
COMMENT ON TABLE "informationsmessage" IS 'A guild''s information message: where it is, the sections it shows and its edited texts.';"""


async def downgrade(db: BaseDBAsyncClient) -> str:
    return """
        DROP TABLE IF EXISTS "informationsmessage";"""


MODELS_STATE = (
    "eJztXW1z2zYS/isYfbl0xvXFVmKnbudmZFtOdOfYOUtO7i7q0JQIWWxIUCXAOJ5O/vvtgi"
    "/iu0hZskQFnk5qA9gl+ABc7C4Wi79atmNQi+93RpyyMW2dkL9aTLfxl3TVHmnps9m8AguE"
    "PrJkWz3WaMSFq48FFE90i1MoMigfu+ZMmA6DUuZZFhY6Y2hosvt5kcfMPz2qCeeeiil1oe"
    "Lz71BsMoN+oxz//Ny690zL0EwDH2VTe0Rd/ON3bDf7ok1MahmJt/BbynJNPM5k2e1t7/xC"
    "tsR+jLSxY3k2m7eePYqpw6Lmnmca+0iDdfeUUVcX1Ii9H3Y/QCIs8l8FCoTr0egdjHmBQS"
    "e6ZyFKrd8mHhsjOEQ+Cf959Y9WDdzGDkPMTSYQpL+++281f2dZ2sJHnb3r3LxoH/0k39Lh"
    "4t6VlRKR1ndJqAvdJ5WAx6ZDBHYGz1PzvsdEPqIJshSw0OFlIA0L5pjOJ1oIagjWcghCl+"
    "B/P/9yeNhuHx++bB+9ef3q+Pj1m5dvoK3sVLbquAT2097b3tUA39WBT8P/ZLAAEZ8jzIXu"
    "Cg0GgGYhPofSfICTVCmEsViYNt0P67cP6xLYzjuDbgojyozaCMVpdh0fl+oc+GfQOZvqbj"
    "46c4oUNtCJdSHSeoJ0a9n6N82i7F5M4c/XL1+WAPSxcyMlHrT6Kfn1XQVVh35dEsQv0Pd8"
    "CLvMsyWMPeiTHqx4CThD2mcEcwIMsoC2Lm4vL6E9VA7Zh87NoNeBP2cgLEzdb14T6jIBFw"
    "J9XAjzcRpk/atuwnublikeNebkfdLFkzaXeCnIg+X4OReXBKrtShO4XTKB29kJPIaPGt5Y"
    "Gz3WXq8zpGrNLluzdcYc0N6oNp7Cr9SqjXcBg6VQ38Bc3izoNuVcv6fLg55koEAvAX2My5"
    "1lgWjQRb72hYpUgVBJ0ZZpYfjLVsJeguCg977bH3Tef5BWKed/WqF6hjWHsvQxVfriKCXR"
    "IybkU2/wjuCf5H/XV920rRa1G/yvhX3SPeHAGvig6Ub8tcPisCh3gVhiKBOUKxjITSwV8A"
    "7GNbMeg3nUkJENpnzpwHozY8mBTVKqgd3owAadn49r3O1VfZ2LUyk9Lr26oc9w8iXX2SWB"
    "y2J94bjUvGf/oo8ZIzAFb+A8fRvy2T6cv4eTJSydT0RXf4g8qYk5BC8Ir0WFb511+med82"
    "5L4jjSx18edNfQEoBijXPopEqittkq+9BOl+gMFDQjeA3sdNIv3adCwGv6453vuo6a7FVw"
    "YfN443W6spXHet0ea92ynAdY0VzHQg2fZ2H9Z//6qsBCyKFNgXzL4C0/G+ZY7BHL5OL3tT"
    "l45nCP4GOE6cn38YFrQhxBSSyKoavhxfvOf9JeiLPL69P00CCDU2Unb95kg/GYQT9MeOtw"
    "ItcDvYCBAr0E9G3R1BaL8aagm9HT6igcC3W6a0YHDvyzbo1u3eOxJn3uaTpaILRLlbR0m3"
    "ItLWit1DSlpik1beVqmlq81OKlFq/kwmRT2Z3ChUvWV1q0opbPFyIHM0J4XMXHrX8ZW9aw"
    "XYE9u9Ne2vjyJExh1YoTiQieLxxnlcEhh6+PKgSHQKvC4BBZl9rIdZgIBFFVGGMkzQSy/f"
    "L4sFKYzfFhSZwNViaxnDiOoG4dKOcUjQxXen1QBUdoVRxvd5BBMdTeYVnTcI008yIYi42A"
    "AnJlByxvB5g26ETZMei3C9SCsHkKc+G4wjE51eg3kB8cXprv8/Z+v309+oOO1+U1jA1AQQ"
    "c0as/E45oGJIT/4OXhq/RMl0ABFXxPul1rJctSNlJ+HL2qgNzRq0LpcZSFlKHZIOB5eYL4"
    "1AHhoLMCTFOkKURHQLsuIVFX768+/U6vry8T8uC0l9Krrm7fn3ZhfkqQoZEpCtQtPp5Sw8"
    "OwrYmTg215PEmGWAV9bTjoK7AFc4XO4sD2OfWGVcBW/+xd9/z2snt+QqJJNmT97tV57+ot"
    "lFFmwJDKkoH8UwzZWefqrHspaaJgxCG76PRk0UQHuepP4Zry7JcK4uyXQmn2S1qYLRvQqu"
    "JYK9uQKjb+uZFWQaaNjkVUQaY7OrCZIFNcKpcY1BiZ0vE2rONtywbeLq1pKk640XHC8Lnc"
    "UH+3LbuHF1XulW7gQTM3arZo967VIS7YJERSALTkwRRT4jBKqO38YRLhEDGlJNDZOXEmsj"
    "LYCNpPmyFPZDdkQ9YRwGzkCcpPhozAj2mckAEQIeO/cdI73/fL5SD6VfJXyTngREbUctg9"
    "hwcGredbVz5J2PBh6vBYh+6pkHz8F3BYQC177xPKX/eIzolOYGqPYQSCl3NcKBp7XDi2Xw"
    "K9vfvtBIfxxDT+cUf+Dn/qsb8njmuH3XNNQV1TPyGfproAPkGPiA38yNTB13Myvdsj9Ct1"
    "H6PGD1PKiPQXBmxtXYynGs4SZCy3YdO8bQpMdcvy4Qu6Id+FPeL4QHHYScpwkhlzViIYFr"
    "9DgIjkFLQGoQITURs5gs8pIqAnLqCEdfAcgzzQ0dRxvsAfLiUWnSAfmBghJza2PINqYorq"
    "TB43v5/hoALuQVPJHGD2bIKrF/xt8SyM0RjETCZ/sP2MIDhJwtroneXcz9ni/pzaJZUzwd"
    "/UVqFaao+76TFCiQQncmpn0C3eGIgImrkze1Ap/8FBSf6Dg7z8B77IrbOLGKdRW4fLbx3O"
    "l8dlPc1JDs+YSEXPzaPSwTQqOmZR6Vz99wSX8GUcxe0q4QfFsQfpGR6oDTU3vGJUz7jXFc"
    "nlLd7qiilWdTcRk5QK19TubELNrL1Bm6FWe7RqO0NtZyivt9rOUAO7V76doXzhyheufOFx"
    "X/iZ74e5cmRvMt7wePVemT888OeEiRfVAcxGe/UMk48dt76kTNKpg38lTj1lra/U6Jk47p"
    "hqMMNpXqLeUlDTpMqeVKeDMFK/ckD/XpEXOhvtPwXNut7poDlFQ5E8fFMFyMM3xThi3YYP"
    "We0mjHJbe1mffES86eDvd9rBCZlqB0P2TjvC347wt4NDWXg4ZOdYb2D9uXaMvx0v462vIg"
    "6KZUFGECjX0U54GJTraEcHVnb+SZk6VmejnzuuTT23lWOfh1V7Zba5EWu0MFIt4Egkn2zk"
    "WbIaI8lu6EzqzkKGanHqEpPJ8B20Lkc6p1G8GT9p7Sn7Xtn3u2rfb4m48L2lOcIicqMWi4"
    "rIY7tYUNzip14gJWJ19USEH5I6ZD9HP2F0KnkBA/rTCTn3p6DPJopSnbiUaqAZGSY8I2jZ"
    "sR2PCQxaxFoS1uJzJfFU5wE19M42PbuYQdAgn8cahFrZN1j12ws+ox/j08sKuxofYyzxXJ"
    "DxOWdEAsqLf91QSy9IKJG9H3H7NLSiDYuEEhtPT/VUMFKZrpqKCKqGfvz1E/GIny9oKBgu"
    "HbueKWx5yms2s8yxfOknInMz59qZM90RmGSyjtUB1AvTqzQUGi70yUQLbgKV2Xqcr9R1Te"
    "OpGPWR8XvJ9wbYXgdcdwAq/wzGStCRrLpfmy2RfVzk3PnTc4S+CmhwyvwbmTUel6+OOaYa"
    "h6F+umCW0HxEhn2fX8PQqWVsZZRBLZ5YOh/EMOdqZdUwntl6Ww8/V9MQV4tOTuLvZsJjMj"
    "x16GtFoexeBUK9GN/3c7bNBCmuH61yGsX0pObPJF+cY6olvlKQpFDvI9tmYlTTKZb34eS4"
    "yAq+r2KHWfxDj33nVU6ES1/b3ziJsQiP2p7gGWOXElMQk+9JdxOn0q3MsYxPnQf/0C06o9"
    "AlhSdm6TfB846Kr+U56LC7mx/ivPv73Tzh1J08XywPSBOPCdOKHYY2uUy/hSefLZN9ocav"
    "8qmSKebhIiMaPmhEob+FB4DVnsGib2Z3Tvr+KInIVK63tUMcircswMXngOM0DTgH3LqLr2"
    "J9v/N35KtueZRLmc7C/Zdg4mRXjeVYbPicsVxEsgP74dHQYRUaFw9wRLgFo8vd8X60LRZo"
    "JXElI6GiDLDjTToKrqJjdic6ZhsPVu3OjuaTggnULUEbvCWoYB8rx9os3vEqNjhjThM9Rf"
    "N8dwgFGzfwBzRT1wttxiCbD0JNYyFGpo6zlttjEqq6FzOkyBp64GAdWZial2++xehDjol1"
    "1f0EMNKHIbvpfux1P8k08y79atIHmWj++kp7d315fkKgl5hWcMhgdnVvsOkJWE6Cuth0yA"
    "Y3vc4liiBTx2xCZ2fdDwNMP6+Px3QmMCH9Tfef3TNZ5lK8IQXLUJs7v+l8ujqRmR8NWOpY"
    "2oSrMsYrTlU/c01bdx81kGMmApUrmoo/mwJydalJ6LhwmJHCp64bo4DDFpi9jU1uhsa4xp"
    "k+41Mnx6hd7HzIMNiC0chzQsR362RK1Qv4px/0u0kjpjP+QN2lHEUx0qaMUsyw6Pi9b9JY"
    "Yax3XtDT4qGaUzZwpPqy800aKNx+0IWgXNROapAmVefvU9Bybt4zauBlhnWNvSyt2h0qMf"
    "gizXwJB3WaVl18seGLLzDBuSbDZ2oKpCShEkffC2Bd4iPJEKuvZMNfiWnPHLf+oh0nU19I"
    "8gsx6NjSXVx0KfPcWq7DHNJG+j/W5T0EubFsHFIetVKGykJl4gdPloRbRSZVhxvkieZH2C"
    "xl7ybJG2D0CmrPLHg83+9D3z/KrjfJ5OXeyDbFctEsadpmxrPskh6kIpNUZJJK+axSPm9H"
    "yudEjr4n52DIjzNq+gFgzDW9FmDCbNcNwmWd+YTKZk/loLZostWNbKMRoUop3uRotS9mXm"
    "LmaoE/Ie2mM432b0/f9wYyGCdS4Ies9/7D9Y0sDJ1iQwY6y+C2rwFeV29lcxm6JL0P91jf"
    "6fd7b69kpE+wQzNkl92LgQaEFxcnZO4nHbLz99pFp3eJjQ34aHXTwtZQ2u9eDWQZnqiDZ/"
    "YGXXiS6Quv2h6bSvmOS7IdZyJW4Ft16ocnxqmUv6DEX4BfWhbaYgdB2H4LPANRsA8+tkkm"
    "v8rauxNGYtb6jykcuRKreMnPUq5y+d+oD2fBal9iBaZOJjzRFtyFxGB7KeMwO2226VagEr"
    "uossa/+M6gfIW/8hVCLZnC4mcHBBIZO7Yt0wowosN/c257BC0INzizKhz/AnOdGSbK2uzB"
    "1xXxVBbH88igMosDBP50GQU0TqZ8f6X3X/6AN8Mcvqy0tY3NCm0lv1Kplkq1VKqlUi1/WN"
    "XST2JbrlBGiW4rqZGmXT3/FiOy9TybiU5gJDnW/xooeD5oBuEOcSwjrgJy8oXSGXEpjDYO"
    "Wk7erdXzV0rl5pXKaIYlsey3i8Ikg+YpMIXjCsfkVKPfQB2SOVr3eXu/374e4SHPNbk5Yx"
    "gXdECTWdvWBHvy1rzUMToTNKya56zjNM1UJld/TFSpkTuqRqo4FhXH0rw4lmfSJKMUtuXK"
    "ZDzTbSV9Mp5wV8UfNFtx45ozozk2Y/kxlzmVOuWiTmNs0Ndqmyy4L4VPzZlm6I85sW/FSZ"
    "/yqZ9PJXj5ZLwPD14dv3rTPnoVwRyVlKGbEzhha2A2wLvUPfOWJHxGeRDJ3C0WB/A018kC"
    "ihlKC0RrSPCMyZzWsyoNuv8ZJFDMhJpElsTl9dXbsHk6/iSbVyYLZ7V0MjmobuMBIJn1Iq"
    "aeYUKZJkUDRQeYlhmnBHEDBmt+Wis2YoOwsEnDpk767ISLZGtP+qgcxNV8KSoH8fpyEBdd"
    "g5jjHym5MbHYRyLNN9+gwBv4nDjRwq23Dybj8koYJCeYHhPgJRy3xHSLyMv8CHLlYWyVwy"
    "j8Xxf+DllUbmd33VbLOsdv83k+m2NJkJU3Z5nVXeU+3jJ5n7icDS/WrItvjEihW4butugq"
    "u4Sv2s1p8m5O9mriYl0leX/xQi1FNn+ec6S56sFeYnNd3YygtINGytdEmMnmLgP8cTD+oU"
    "N5GuKXCl9bxe4obU9pe/W0PXQ3/RtdMoWq3rzFYj0Pbc8/o7YrVfJiWl1o4SqXz3Mrdcoh"
    "sU5l46tjjqlmm8wTlGsufEmmmxcgUYh0MYOGAb+yOJPA8FwKzVzaHxZIxyg4F7A4dVBIu+"
    "nUQZ2r/54QnT0OWefyEn6zrPTeRZXzAu0KxwXahacF2unDAkovVXqp0kszein8I3hZSHlO"
    "q8X6KaYA4yqgfHf0Ucpn8BwT3lNbTjfNZ6CioMt2JSlm2Fs66jyXXAFeegWun8B/DlmtOy"
    "cLyLcg3rGxF076htaS45FLrEbjCTHAQPKFGtoYsLl33Me6A1JEr8Zk+TGhQuMeKFem8GQS"
    "jBlluiUeczRvy9ELVooSHqmhmSCTdQ3Hwf7h67UAf359e3rZJR9uume9fi8YhGjTRFZi0f"
    "zEx023c7ml5qMKuFUBt1sRcPsRV9c+qDz+C+XbjYlGewvNRrli81jzheG1MMIE06yZzHM8"
    "TqA5FeMpcSZQ6jHMNyN5Etz73cPENBgDG6gE2YjaJ3EbsiEbTCkxDWJyEs0jbGZTG5Y78j"
    "ClTAbiBq+ImbJdwfcwJw5G7T6SieXxKaZXJN6MU1f4rQFY4joP8IQ7zJGDe913+AwA0RzJ"
    "p1iPMos2cTyBvfWZyTl5QkyBbV364GIOb+wzoTq8lXxWxVw7RaE+8gVUqI8K9dkRC1CF+j"
    "zLVXvucqE+SUoV6rPpUJ9wMao7jnE6NYqbHsVtsWx2Sd6pjbEmb4zdcqkEZ0waWV5qxXhh"
    "i4WGC/IikkPWDInVoVFxQ2fwuWOGJqITfAKaFGgYREfYsVVHAP0IA1KG7OfoZ8gI/IBJ8g"
    "KG4acTcm7yseMaPpve+b5fP3Ep1cYuNUx4RtCyY6PJg9YE1pKwFp8riac6D6ihd7bp2cUM"
    "ggb5PKoZILWMizK5VVViBfP1x3DFZI2OJzlnVvcldqhrjqd532JQU/o16vM2W7P9vEMT84"
    "kxT8V27lfqhh6gbBhUwV7PnKSZ2VEPX7+uEO8ErYoT7WNd6lYy+DRqgBg0byaAB5WuKjgo"
    "uangIOeigqJLH4o3uYovfXi2fa212TYr28Ha6PLy/f9gKCEi"
)
