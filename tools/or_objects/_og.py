"""Object groups the readers report, by the object code's first digit (Oregon's Program Budgeting and Accounting Manual):
'sal' 100 salaries, 'ben' 200 associated payroll costs (benefits), 'svc' 300 purchased services (contracts, professional
and technical services, property services, travel, communication, tuition), 'sup' 400 supplies and materials, 'cap' 500
capital outlay, 'oth' 600-900 other objects (insurance and judgments, dues and fees, taxes, transfers).

Each record also carries `object`: the object code the book prints where the reader sums object lines (3 digits, e.g.
'390', '650'), or the major object ('300') where the book prints only major objects or their subtotals."""
OGS = ('sal', 'ben', 'svc', 'sup', 'cap', 'oth')
BY_DIGIT = {'1': 'sal', '2': 'ben', '3': 'svc', '4': 'sup', '5': 'cap'}
MAJOR = {'sal': '100', 'ben': '200', 'svc': '300', 'sup': '400', 'cap': '500', 'oth': '600'}


def og_of(code):
    """Object group of an object code ('111', '0390', '3', '300')."""
    return BY_DIGIT.get(str(code).lstrip('0')[:1], 'oth')
