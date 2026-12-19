#!/usr/bin/env python3
"""Company list: Chennai + Coimbatore employers (curated + harvested from LinkedIn results) -> companies.json"""
import json, re

CHENNAI = """Zoho|Freshworks|Chargebee|Kissflow|Uniphore|Gupshup|Zuora|ZoomInfo|Zendesk|Sprinklr|Ramco Systems|Hexaware|Cognizant|Virtusa|Aspire Systems|Saksoft|Intellect Design Arena|Polaris Consulting|Sutherland|CSS Corp|Infosys BPM|Agilisium|Tiger Analytics|LatentView|FourKites|Atlan|Kovai.co|Zeta|Bahwan Cybertek|Mad Street Den|Zifo|GoFrugal|Indium Software|Tessolve|Ideas2IT|Springworks|Wizcommerce|PayPal|Ford Business Solutions|Dassault Systemes|Verizon|Walmart Global Tech|Ascendion|Mphasis|Sify|Paycor|Brillio|Capgemini|Accenture|Deloitte|KPMG|Citi|Standard Chartered|HCL|Wipro|Tech Mahindra|Infosys|DXC|Fidelity|BNY Mellon|State Street|Societe Generale|HSBC|Barclays|JPMorgan|Amazon|Microsoft|Oracle|SAP|Cisco|Dell|Nokia|Bosch|Siemens|Schneider Electric|Honeywell|Caterpillar|Hyundai|Royal Enfield|TVS Motor|Ashok Leyland|Murugappa|Cholamandalam|Sundaram Finance|Shriram|Muthoot|Equitas|Kotak|Bajaj Finserv|Apollo Hospitals|Sun TV|Pearson|McGraw Hill|Thomson Reuters|Wolters Kluwer|Elsevier|Springer Nature|Zebra Technologies|Mastercard|Visa|Cars24|Bounce|Ather Energy|Meesho|Swiggy|Zomato|PhonePe|Razorpay|CRED|Groww|Slice|Juspay|Cashfree|Pine Labs|Setu|Navi|Lenskart|Nykaa|Urban Company|Mobikwik|Paytm|Dream11|Unacademy|Vedantu|upGrad|Simplilearn|Coursera|Udemy|Whatfix|Postman|BrowserStack|ClearTax|CleverTap|MoEngage|WebEngage|Netcore|Zenoti|Haptik|Yellow.ai|Darwinbox|LeadSquared|Mindtickle|Mu Sigma|Fractal|Sigmoid|Thoughtworks|Publicis Sapient|EPAM|HashedIn|Kaleyra|Exotel|Ozonetel|Knowlarity|Scaler|Gainsight|Vymo|Capillary|Unbxd|Amagi|Zeotap|Icertis|Druva|Nutanix|Sumo Logic|ThoughtSpot|Cohesity|Rubrik|Netskope|Observe.AI|Draup|Pocket FM|Zetwerk|Rapido|Practo|Healthifyme|Perfios|Signzy|IDfy|Digio|Freshdesk|Payoda|Ampcus|Kaar Technologies|Zuci Systems|OptiSol|Cybage|Maveric Systems|NetApp|Flex|Medtronic|GE Healthcare|Philips|Matrimony.com|Everstage|Kaleidofin|Cyient|Quest Global|LTIMindtree|Coforge|Persistent Systems|Zensar|Happiest Minds|Sonata Software|Birlasoft|NIIT|Mastek|Genpact|WNS|Concentrix|Teleperformance|Firstsource|Conduent|Kore.ai|NetSuite|ServiceNow|Workday|Adobe|Intuit|VMware|Juniper Networks|Palo Alto Networks|Fortinet|Zscaler|CrowdStrike|Okta|Splunk|Elastic|Datadog|New Relic|Dynatrace|PagerDuty|Atlassian|GitLab|HashiCorp|MongoDB|Snowflake|Databricks|Confluent|Twilio|Mailchimp|HubSpot|Salesforce|Intercom|Gong|Outreach|Salesloft|Apollo.io|6sense|Demandbase|Clari|Highspot|Seismic|Uberflip|Qualified|Wix|Shopify|BigCommerce|Webflow|Contentful|Notion|Figma|Canva|Airtable|Asana|monday.com|Miro|Stripe|Coinbase|Rippling|Deel|Remote.com|Toast|Procore|Autodesk|PTC|Ansys|Synopsys|Cadence|Arista|Western Digital|Micron|Qualcomm|Intel|AMD|NVIDIA|Texas Instruments|Zilingo|Postman|Tata Elxsi|Tata Consultancy Services|Lucas TVS|Wheels India|Sanmar|Carborundum Universal|Tube Investments|Amara Raja|Greaves Cotton|Hatsun Agro|GRT Jewellers|Naturals|Sutherland Global|Chennai Super Kings""".split("|")

COIMBATORE = """Kovai.co|GoFrugal|Robert Bosch|KGiSL|Aspire Systems|Cheran Systems|Pricol|Lakshmi Machine Works|Elgi Equipments|Roots Industries|Shanthi Gears|CRI Pumps|Sakthi Group|Kumaran Systems|InFynd|Emapta Global|Tessolve|Soliton Technologies|Fingent|Zoho|Cognizant|Infosys|Wipro|TCS|Hexaware|Amazon|Concentrix|Teleperformance|CGI|ZF|Trimble|Cimpress|Loyalty Juggernaut|Excelsoft|Comcast|Veeva|Bosch Global Software|Texas Instruments|Ness Digital Engineering|Qualcomm|Tata Elxsi|Mphasis|Capgemini|Accenture|Deloitte|HCL|Tech Mahindra|DXC|Virtusa|Sutherland|Genpact|Conduent|Freshworks|Kissflow|Ampcus|Zuci Systems|Bannari Amman|City Union Bank|Tamilnad Mercantile Bank|Ucal|Suguna|Sri Krishna|PSG|Karpagam|Rathinam""".split("|")

def norm(n): return re.sub(r"\s+", " ", n).strip()

if __name__ == "__main__":
    comp = {}
    for city, lst in (("Chennai", CHENNAI), ("Coimbatore", COIMBATORE)):
        for n in lst:
            n = norm(n)
            if n and n.lower() not in comp:
                comp[n.lower()] = dict(name=n, city=city, src="curated")
    for f in ("raw.json", "raw_li.json"):
        try:
            for j in json.load(open(f)):
                l = j["location"].lower()
                if any(k in l for k in ("chennai", "coimbatore", "tamil nadu", "madurai", "tiruchirappalli")) and j["source"] == "LinkedIn":
                    n = norm(j["company"])
                    if n and n.lower() not in comp:
                        comp[n.lower()] = dict(name=n, city="Chennai" if "chennai" in l else "Coimbatore" if "coimbatore" in l else "Tamil Nadu", src="linkedin")
        except FileNotFoundError:
            pass
    json.dump(list(comp.values()), open("companies.json", "w"), indent=0)
    print(len(comp), "companies")
