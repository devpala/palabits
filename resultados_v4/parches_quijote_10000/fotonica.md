Bits por letra en texto nuevo (menos es mejor); entre paréntesis, cuánto empeora contra el ideal.

| Modelo | % en luz | ideal | ruido 1% | ruido 2% | ruido 5% | ruido 10% | ruido 20% | ruido 30% | 8 bits | 6 bits | 4 bits | 3 bits | chip realista (5% + 6 bits) | chip barato (10% + 4 bits) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bit_parches | 96% | 1.729 | 1.741 (+1%) | 1.781 (+3%) | 2.197 (+27%) | 4.000 (+131%) | 8.181 (+373%) | 11.659 (+574%) | 1.760 (+2%) | 2.781 (+61%) | 9.887 (+472%) | 17.088 (+888%) | 3.393 (+96%) | 10.275 (+494%) |
| bit_parches_ternario | 96% | 1.867 | 1.872 (+0%) | 1.886 (+1%) | 2.007 (+7%) | 2.575 (+38%) | 4.407 (+136%) | 6.281 (+236%) | 1.871 (+0%) | 1.946 (+4%) | 4.090 (+119%) | 8.344 (+347%) | 2.106 (+13%) | 4.604 (+147%) |
| byte | 92% | 1.684 | 1.688 (+0%) | 1.700 (+1%) | 1.798 (+7%) | 2.281 (+36%) | 4.244 (+152%) | 5.985 (+255%) | 1.693 (+1%) | 1.882 (+12%) | 5.220 (+210%) | 10.306 (+512%) | 2.038 (+21%) | 5.514 (+228%) |

### bit_parches en un chip realista (ruido 5% + 6 bits)

```
Dijo don Quijote a Sancho: ':''más
rusada ruinellas,
que solos puedieron con siendras alemos.
'Vorrizasmos y llasos y estano de unosla

consias los ostraño don a An bisiezas mi eleror yo, cuando, dige Pata-
cuandirado pocontante, taríz(esantantades, ya yo son e el
no quese ponena, en
frima.


Elo damlón a lo,
denunario, y a h
```

### bit_parches_ternario en un chip realista (ruido 5% + 6 bits)

```
Dijo don Quijote a Sancho: #Tertarros; porque, Valíme la
sobredito ancho caballero de los tengantes pecho, por aquella dese
porde; mas manos, más dejades veros a Llegarme del Sancho, con la motay
de florta, gran buena rosa podr y el ánimio, sin tendiendo los de estos
que acrecienta a no era el entemidoso a lícito a venta de n
```

### byte en un chip realista (ruido 5% + 6 bits)

```
Dijo don Quijote a Sancho: los
entrarones a la donde gar, y, abundaron podaían solas y atacas y
gobernadores de cabras de sus abunos cuadrilleros y engendien al vizcaño,
para quitalle la maneriega, arrendarando entoncer dél nina divina: ¡adere
falige hoy de mis enallabamientos pidosores! ¡calla yo soberaya perle el
dejo en An
```

