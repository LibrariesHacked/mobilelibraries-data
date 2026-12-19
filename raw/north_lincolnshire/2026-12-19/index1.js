//$.getScript('http://maps.northlincs.gov.uk/public/mobile_library/index1.js');
//$('#map').remove();
//$('#parishselect').remove();

var dates11 = [];
var dates12 = [];
var dates13 = [];
var dates14 = [];
var dates15 = [];
var dates16 = [];
var dates22 = [];
var dates23 = [];

var dates24 = [];
var dates26 = [];
var dates32 = [];
var dates33 = [];
var dates34 = [];
var dates35 = [];
var dates36 = [];



$.getScript('https://s.northlincs.gov.uk/scripts/common/leaflet0.7/leaflet0.7.js').done(function() {
	$.getScript('https://s.northlincs.gov.uk/scripts/common/leaflet0.7/proj4leaflet0.7.js').done(function () {
        $.getScript('https://s.northlincs.gov.uk/scripts/common/leaflet0.7/proj4leaflet0.7src.js').done(function () {
            $.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/nlc_boundary1.js').done(function () {
                $.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/parish.js').done(function () {
                    $.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/mobile_libraryosm.js').done(function () {
						$.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/mask.js').done(function () {
                        $.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/libraries1.js').done(function () {
                            $.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/layers/calendar.js').done(function () {
                                $.getScript('https://s.northlincs.gov.uk/scripts/common/js/L.Control.Locate.min.js').done(function () {
                                   
                                                $.getScript('https://s.northlincs.gov.uk/scripts/common/js/Leaflet.MakiMarkers.js').done(function () {
                                                    $.getScript('https://s.northlincs.gov.uk/scripts/common/js/jquery-ui.min.js').done(function () {
                                                        $.getScript('https://s.northlincs.gov.uk/scripts/common/js/easy-button.js').done(function(){
                                                        $.getScript('https://s.northlincs.gov.uk/scripts/common/js/leaflet.label-src.js').done(function () {
															$.getScript('https://s.northlincs.gov.uk/scripts/common/js/leaflet-gesture-handling.min.js').done(function() {
																$.getScript('https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/localinfo.js');
                                                            //$.getScript('http://maps.northlincs.gov.uk/geo/localinfo/widget/getJS.ashx?widgetaddresssearch.min.js&widgetlibs.min.js').done(function() {

                                                            $("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/common/css/jquery-ui-1.10.4.custom.css"
                                                            }).appendTo("head");
                                                            $("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/common/leaflet0.7/leaflet0.7.css"
                                                            }).appendTo("head");
                                                            $("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/common/leaflet0.7/LeafletStyleSheet.css"
                                                            }).appendTo("head");
                                                            $("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/common/css/L.Control.Locate.min.css"
                                                            }).appendTo("head");
															$("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/common/css/sb-admin-2.css"
                                                            }).appendTo("head");
                                                            $("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/northlincs/mobile_library/css/main.css"
                                                            }).appendTo("head");
                                                            $("<link/>", {
                                                                rel: "stylesheet",
                                                                type: "text/css",
                                                                href: "https://s.northlincs.gov.uk/scripts/common/css/leaflet.label.css"
                                                            }).appendTo("head");
															
                                                            $("<link/>", {rel: "stylesheet", type: "text/css", href: "https://s.northlincs.gov.uk/scripts/common/css/easy-button.css"}).appendTo("head");
                                                            $("#mapcontainer").append('<div id="map_box" class="card shadow mb-4"><div  class="card-header py-3"><h2 id="map_toggle" style="cursor:pointer;" class="m-0 font-weight-bold text-primary">Hide map</h2></div><div id="card_body" class="card-body"><div id="map" style="width:100%; margin-bottom:16px; height:500px; position:relative;"><input aria-label="address search box" id="city" onkeypress="wireupautocomplete()" style="margin-left:50px; margin-top:5px; position:absolute; z-index:999999999999; top:0px; font-size:12px;" placeholder="Search for a Street" /></div></div>');
                                                            $("#mapcontainer").before('<select title="parish select box" style="width:250px; height:30px; margin:16px;" id="parishselect"></select>' + '<div id="parishlist"></div><br><br>');
															//$('.contenteditor:eq(1) p:gt(5)').remove();
															$('#city').on('click',function(){$('#city').focus();});


															$('#map_toggle').on('click',function(){
																if(this.innerText == 'Hide map'){
																	this.innerText = 'Show map';
																	$('#card_body').hide();
																}else{
																	this.innerText = 'Hide map';
																	$('#card_body').show();
																}
															})
                                                            var options = '';
                                                            options += '<option value="">-- Select a Parish --</option>';
                                                            parisharray = [];
                                                            for(var y = 0;y < parish.features.length; y++){
                                                                parisharray[y] = parish.features[y].properties.name;

                                                            }
                                                            parisharray.sort();

                                                            for(var y = 0;y < parish.features.length; y++){
                                                                options += '<option value="' + parisharray[y] + '">' + parisharray[y] + '</option>';
                                                            }
                                                            $("#parishselect").html(options);


                                                            $("#parishselect").change(function () {
                                                                $('#parishlist').empty();
                                                                var count = 0;
                                                                cparish = $("#parishselect").val();
                                                                for(var y = 0;y < library.features.length;y++){
                                                                    if (cparish == library.features[y].properties.name){
                                                                        count = count + 1
																		next_stop = getnextstop(library.features[y].properties.route_no);
																		$('#parishlist').append('<p>' + '<strong>Location: </strong>' + library.features[y].properties.addr + '<strong>   Day: </strong>' + library.features[y].properties.day + '<strong>   Time: </strong>' + library.features[y].properties.time + '<strong>   Next stop: </strong>' + next_stop + '</p>')
 
                                                                        //$('#parishlist').append('<p>' + '<strong>Location: </strong>' + library.features[y].properties.addr + '<strong>   Route Number: </strong>' + library.features[y].properties.route_no + '<strong>   Stop Number: </strong>' + library.features[y].properties.stopno + '</p>')
                                                                    }
                                                                }
                                                                if (count == 0){
                                                                    $('#parishlist').append('<p>No stops in this parish.</p>');
                                                                }
                                                                for(var y = 0;y < parish.features.length; y++){
                                                                    if (cparish == parish.features[y].properties.name){
																		
                                                                        mat.setView([parish.features[y].properties.Y,parish.features[y].properties.X],13);
                                                                    }
                                                                }
                                                            });



                                                            var test;

															//12,22,32 = 12a
															//var dates12a = ['3/11/2020', '10/11/2020', '17/11/2020', '24/11/2020', '1/12/2020', '8/12/2020', '15/12/2020', '5/01/2021','12/01/2021','19/01/2021','26/01/2021','2/02/2021','9/02/2021','16/02/2021','23/02/2021','2/03/2021','9/03/2021','16/03/2021','23/03/2021','30/03/2021','13/04/2021','20/04/2021','27/04/2021','11/05/2021','18/05/2021','25/05/2021','8/06/2021','15/06/2021','22/06/2021','29/06/2021','6/07/2021','13/07/2021','20/07/2021','27/07/2021','3/08/2021','10/08/2021','17/08/2021','24/08/2021','7/09/2021','14/09/2021','21/09/2021','28/09/2021','5/10/2021','12/10/2021','19/10/2021','26/10/2021','2/11/2021','9/11/2021','16/11/2021','23/11/2021','30/11/2021','7/12/2021','14/12/2021','21/12/2021','4/01/2022','11/01/2022'];

                                                            var dates12a = ['17/11/2026','1/12/2026','15/12/2026','12/01/2027','26/01/2027','9/02/2027','23/02/2027','9/03/2027','6/04/2027','20/04/2027','18/05/2027','15/06/2027','29/06/2027','13/07/2027','27/07/2027','10/08/2027','24/08/2027','7/09/2027','21/09/2027','5/10/2027','19/10/2027','2/11/2027','16/11/2027','30/11/2027','14/12/2027'];
															var dates11a = ['7/12/2026','18/01/2027','8/02/2027','1/03/2027','12/04/2027','24/05/2027','14/06/2027','5/07/2027','26/07/2027','16/08/2027','6/09/2027','27/09/2027','18/10/2027','8/11/2027','29/11/2027'];
															var dates13a = ['18/11/2026','9/12/2026','20/01/2027','10/02/2027','3/03/2027','14/04/2027','5/05/2027','26/05/2027','16/06/2027','7/07/2027','28/07/2027','18/08/2027','8/09/2027','29/09/2027','20/10/2027','10/11/2027','1/12/2027'];
															var dates14a = ['19/11/2026','10/12/2026','21/01/2027','11/02/2027','4/03/2027','15/04/2027','6/05/2027','27/05/2027','17/06/2027','8/07/2027','29/07/2027','19/08/2027','9/09/2027','30/09/2027','21/10/2027','11/11/2027','2/12/2027'];
															var dates15a = ['20/11/2026','11/12/2026','22/01/2027','12/02/2027','5/03/2027','16/04/2026','7/05/2027','28/05/2027','18/06/2027','9/07/2027','30/07/2027','20/08/2027','10/09/2027','1/10/2027','22/10/2027','12/11/2027','3/12/2027'];
															//not used
															var dates16a = ['11/12/2021'];
															
															var dates22a = ['23/11/2026','14/12/2026','4/01/2027','25/01/2027','8/03/2027','19/04/2027','10/05/2027','21/06/2027','12/07/2027','2/08/2027','23/08/2027','13/09/2027','4/10/2027','25/10/2027','15/11/2027','6/12/2027'];
															var dates23a = ['25/11/2026','16/12/2026', '6/01/2027','27/01/2027','10/03/2027','21/04/2027','12/05/2027','2/06/2027','23/06/2027','14/07/2027','4/08/2027','25/08/2027','15/09/2027','6/10/2027','27/10/2027','17/11/2027','8/12/2027'];
															var dates24a = ['26/11/2026','17/12/2026','7/01/2027','28/01/2027','11/03/2027','22/04/2027','13/05/2027','3/06/2027','24/06/2027','15/07/2027','5/08/2027','26/08/2027','16/09/2027','7/10/2027','28/10/2027','18/11/2027','9/12/2027'];
															//not used
															var dates26a = ['7/01/2022'];
															// 26 is now 25
															var dates32a = ['30/11/2026','21/12/2026','11/01/2027','1/02/2027','22/02/2027','15/03/2027','5/04/2027','26/04/2027','17/05/2027','7/06/2027','28/06/2027','19/07/2027','9/08/2027','20/09/2027','11/10/2027','1/11/2027','22/11/2027','13/12/2027'];
															var dates33a = ['2/12/2026','23/12/2026','13/01/2027','3/02/2027','24/02/2027','17/03/2027','7/04/2027','28/04/2027','19/05/2027','9/06/2027','30/06/2027','21/07/2027','11/08/2027','1/09/2027','22/09/2027','13/10/2027','3/11/2027','24/11/2027','15/12/2027'];
															var dates34a = ['3/12/2026','24/12/2026','14/01/2027','4/02/2026','25/02/2027','18/03/2027','8/04/2027','29/04/2027','20/05/2027','10/06/2027','1/07/2027','22/07/2027','12/08/2027','2/09/2027','23/09/2027','14/10/2027','4/11/2027','25/11/2027','16/12/2027'];
															var dates35a = ['13/11/2026','4/12/2026','15/01/2027','5/02/2027','26/02/2027','19/03/2027','9/04/2027','30/04/2027','21/05/2027','11/06/2027','2/07/2027','23/07/2027','13/08/2027','3/09/2027','24/09/2027','15/10/2027','5/11/2027','26/11/2027','17/12/2027'];
															// not used
															var dates36a = ['15/01/2022'];
                                                            
															

                                                            var latlngs11 = [];
                                                            var latlngs12 = [];
                                                            var latlngs13 = [];
                                                            var latlngs14 = [];
                                                            var latlngs15 = [];
                                                            var latlngs16 = [];
                                                            var latlngs22 = [];
                                                            var latlngs23 = [];
                                                            var latlngs24 = [];
                                                            var latlngs26 = [];
                                                            var latlngs32 = [];
                                                            var latlngs33 = [];
                                                            var latlngs34 = [];
                                                            var latlngs35 = [];
                                                            var latlngs36 = [];


                                                            date = new Date();
                                                            month1 = ((date.getMonth() + 1) < 10 ? '0' : '') + (date.getMonth() + 1);
                                                            day1 = date.getDate();
                                                            year1 = date.getFullYear();
                                                            hours1 = date.getHours();
                                                            minutes = date.getMinutes();
                                                            checktime = new Date(month1 + '/' + day1 + '/' + year1 + ' ' + hours1 + ':' + minutes + ':' + '00').getTime();


                                                            for (var y = 0; y < dates11a.length; y++) {
                                                                mat = dates11a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
																	
                                                                    dates11.push(dates11a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates12a.length; y++) {
                                                                mat = dates12a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates12.push(dates12a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates13a.length; y++) {
                                                                mat = dates13a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates13.push(dates13a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates14a.length; y++) {
                                                                mat = dates14a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates14.push(dates14a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates15a.length; y++) {
                                                                mat = dates15a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates15.push(dates15a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates16a.length; y++) {
                                                                mat = dates16a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates16.push(dates16a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates22a.length; y++) {
                                                                mat = dates22a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates22.push(dates22a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates23a.length; y++) {
                                                                mat = dates23a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates23.push(dates23a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates24a.length; y++) {
                                                                mat = dates24a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates24.push(dates24a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates26a.length; y++) {
                                                                mat = dates26a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates26.push(dates26a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates32a.length; y++) {
                                                                mat = dates32a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates32.push(dates32a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates33a.length; y++) {
                                                                mat = dates33a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates33.push(dates33a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates34a.length; y++) {
                                                                mat = dates34a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates34.push(dates34a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates35a.length; y++) {
                                                                mat = dates35a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates35.push(dates35a[y]);
                                                                }
                                                            }
                                                            for (var y = 0; y < dates36a.length; y++) {
                                                                mat = dates36a[y].split('/');
                                                                checkdate = new Date(mat[1] + '/' + mat[0] + '/' + mat[2]).getTime();
                                                                checkdate1 = new Date(month1 + '/' + day1 + '/' + year1).getTime();
                                                                if (checkdate >= checkdate1) {
                                                                    dates36.push(dates36a[y]);
                                                                }
                                                            }



                                                            
                                                                map = new L.Map('map', {
                                                                    continuousWorld: true,
                                                                    worldCopyJump: false,
																	keyboard:false,
																	gestureHandling: true
                                                                });

                                                                basemap = L.tileLayer('https://t0.ads.astuntechnology.com/northlincs-gov-uk/ospremium/tiles/ospremiumwebmerc_EPSG3857/{z}/{x}/{y}.png', {
                                                                    layers: 'ospremiumbw',
                                                                    format: 'image/png',
                                                                    transparent: true,
                                                                    maxZoom: 14,
                                                                    minZoom: 5,
																	continuousWorld: true,
																	attribution: '© Crown copyright and database rights 2019. Ordnance Survey 0100023560'
																}).addTo(map);

																basemap.on('tileload', function (tileEvent) {
																	tileEvent.tile.setAttribute('alt', 'Map tile image');
																});

                                                            mat = map;
//new L.Control.GeoSearch({
//    provider: new L.GeoSearch.Provider.Google(),
//    retainZoomLevel: true,
//    showMarker: false,
//}).addTo(map);


                                                            var nlc_boundarylayer = L.geoJson(nlc_boundary, {
                                                                style: function (feature) {
                                                                    return {
                                                                        color: "#000000",
                                                                        fillColor: "#9e4823",
                                                                        weight: 6,
                                                                        opacity: 1,
                                                                        fillOpacity: 0
                                                                    };
                                                                }

                                                            }).addTo(map);

                                                            map.fitBounds(nlc_boundarylayer.getBounds());
															map.setMaxBounds(nlc_boundarylayer.getBounds());
															var masklayer = L.geoJson(mask, {
																style: function (feature) {
																	return {color: 'white',
																			fillColor: 'white',
																			weight: 1,
																			opacity: 0.3,
																			fillOpacity: 0.7};
																}

															}).addTo(map);

                                                            
                                                            var home = {
                                                                lat: 70.3,
                                                                lng: 50.5,
                                                                zoom: 8
                                                            };

                                                            L.easyButton('fa-home',function(btn,map){
                                                                mat.fitBounds(nlc_boundarylayer.getBounds());
                                                            },'Zoom To Home').addTo(map);

															document.getElementsByClassName('leaflet-bar-part')[0].setAttribute('aria-label', 'map home button');
															document.getElementsByClassName('fa-home')[0].setAttribute('aria-label', 'map home button icon');
															

                                                            //console.log(fred);
                                                            //var url = 'http://maps.northlincs.gov.uk/iSharewebin.Web/getdata.aspx?callback=response&type=jsonp&service=LocationSearch&RequestType=LocationSearch&pagesize=100&startnum=1&location=' + matt;
                                                            //jQuery.ajax({
                                                            //    //url: "//maps.northlincs.gov.uk/Astun.iShareMaps.Web/getdata.aspx?callback=?&type=jsonp&service=LocationSearch&RequestType=LocationSearch&pagesize=100&startnum=1&location=",
                                                            //    url: "//maps.northlincs.gov.uk/iSharewebin.Web/getdata.aspx?callback=?&type=jsonp&service=LocationSearch&RequestType=LocationSearch&pagesize=100&startnum=1&location=" + matt,
                                                            //    dataType: "jsonp",
                                                            //    data: {
                                                            //
                                                            //        //style: "full",
                                                            //        maxRows: 12
                                                            //        //name_startsWith: request.term
                                                            //    },
                                                            //    success: function (data) {
                                                            //        //alert(data.total);
                                                            //        matt1 = data;
                                                            //    }
                                                            //});


//    var s = L.tileLayer.wms("http://nlc32424/iShareGIS5.4.Web/getows.ashx?mapsource=NLINCSGIS/TCTopoArea&service=WMS&request=GetCapabilities",{
//        layers: 'colour_cache_EPSG27700',
//        format: 'image/png',
//        transparent: true,
//        continuousWorld: true
//    }).addTo(map);

                                                            var icon = L.MakiMarkers.icon({
                                                                icon: "library",
                                                                opacity: 0.3,
                                                                color: "#FF1B08",
                                                                size: "s"
                                                            });
                                                            var icon3 = L.MakiMarkers.icon({
                                                                icon: "town-hall",
                                                                opacity: 0.3,
                                                                color: "#784280",
                                                                size: "s"
                                                            });
                                                            var icon1 = L.divIcon({
																className: 'marker-icon ',
																iconSize: [20, 20],
																html: '<i class="fas fa-home fa-2x"></i>'
															})

//    day1 = 23;
//    month1 = '01';
//    year1 = 2016;


                                                            L.control.locate({locateOptions: {maxZoom: 8}}).addTo(map);
															document.getElementsByClassName('fa-map-marker')[0].setAttribute('aria-label', 'map location button icon');


                                                            librarylayer = L.geoJson(library, {
                                                                onEachFeature: function (feature, layer) {
                                                                    var textdate = dates11[0].split('/');
                                                                    if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                    var textdate1 = dates11[1].split('/');
                                                                    if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                    var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                    var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                    if (feature.properties.id == 11) {
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates11[0]) {
                                                                            var textdate = dates11[0].split('/');
                                                                            if(textdate[0].length == 1){textdate[0] = 0 + textdate[0]; console.log(textdate[0]);}
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                var labelcontent = dates11[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                                layer.bindPopup(popcontent);
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                var labelcontent = dates11[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                                layer.bindPopup(popcontent);
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            var labelcontent = dates11[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                            layer.bindPopup(popcontent);
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 12) {
                                                                        var textdate = dates12[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates12[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates12[0]) {
																			
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + ',22,32' + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + 'Fortnightly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates12[1];
																				
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + ',22,32' + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + 'Fortnightly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates12[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + ',22,32' + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + 'Fortnightly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates12[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 13) {
                                                                        var textdate = dates13[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates13[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates13[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates13[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates13[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates13[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 14) {
                                                                        var textdate = dates14[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates14[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates14[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates14[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates14[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates14[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 15) {
                                                                        var textdate = dates15[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates15[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates15[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates15[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates15[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates15[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 16) {
                                                                        var textdate = dates16[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates16[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates16[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates16[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates16[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates16[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 21) {
                                                                        var textdate = dates22[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates22[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates22[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates22[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates22[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates22[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 23) {
                                                                        var textdate = dates23[0].split('/');
                                                                       
                                                                        
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates23[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates23[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates23[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates23[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates23[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }

                                                                    }
                                                                    if (feature.properties.id == 24) {
                                                                        var textdate = dates24[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates24[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates24[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates24[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates24[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates24[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 26) {
                                                                        var textdate = dates26[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates26[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates26[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates26[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates26[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates26[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 31) {
                                                                        var textdate = dates32[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates32[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates32[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates32[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates32[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates32[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 33) {
                                                                        var textdate = dates33[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates33[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates33[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates33[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates33[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates33[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 34) {
                                                                        var textdate = dates34[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates34[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates34[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates34[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates34[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates34[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 35) {
                                                                        var textdate = dates35[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates35[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates35[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates35[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates35[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates35[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 36) {
                                                                        var textdate = dates36[0].split('/');
                                                                        if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
                                                                        var textdate1 = dates36[1].split('/');
                                                                        if(textdate1[0].length == 1){textdate1[0] = 0 + textdate1[0];}
                                                                        var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
                                                                        var textdate1a = textdate1[0] + '/' + textdate1[1] + '/' + textdate1[2];
                                                                        if ((day1 + '/' + month1 + '/' + year1) == dates36[0]) {
                                                                            if (checktime > new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdate1a + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates36[1];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            } else {
                                                                                var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                                layer.bindPopup(popcontent);
                                                                                var labelcontent = dates36[0];
                                                                                layer.bindLabel(labelcontent, {noHide: true});
                                                                            }
                                                                        } else {
                                                                            var popcontent = '<strong>Route number: </strong>' + feature.properties.route_no + '<br>' + '<strong>Stop number: </strong>' + feature.properties.stopno + '<br>' + '<strong>Frequency: </strong>' + '3 Weekly' + '<br>' + '<strong>Next stop: </strong>' + textdatea + '<br>' + '<strong>Day: </strong>' + feature.properties.day + '<br>' + '<strong>Time: </strong>' + feature.properties.time + '<br>' + '<strong>Location: </strong>' + feature.properties.addr;
                                                                            layer.bindPopup(popcontent);
                                                                            var labelcontent = dates36[0];
                                                                            layer.bindLabel(labelcontent, {noHide: true});
                                                                        }
                                                                    }
                                                                },
                                                                pointToLayer: function (feature, latlng) {
                                                                    if (feature.properties.id == 11) {
                                                                        for (var x = 0; x < dates11.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates11[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs11.push(latlng);
                                                                                    test = 11;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs11.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs11.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }

                                                                    }
                                                                    if (feature.properties.id == 12) {
                                                                        for (var x = 0; x < dates12.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates12[x]) {
																				
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs12.push(latlng);
                                                                                    test = 12;
																					
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs12.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs12.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 13) {
                                                                        for (var x = 0; x < dates13.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates13[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs13.push(latlng);
                                                                                    test = 13;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs13.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs23.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 14) {
                                                                        for (var x = 0; x < dates14.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates14[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs14.push(latlng);
                                                                                    test = 14;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs14.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs14.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }

                                                                    }
                                                                    if (feature.properties.id == 15) {
                                                                        for (var x = 0; x < dates15.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates15[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs15.push(latlng);
                                                                                    test = 15;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs15.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs15.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 16) {
                                                                        for (var x = 0; x < dates16.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates16[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs16.push(latlng);
                                                                                    test = 16;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs16.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs16.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 21) {
                                                                        for (var x = 0; x < dates22.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates22[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs22.push(latlng);
                                                                                    test = 22;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs22.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs22.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }

                                                                    }
                                                                    if (feature.properties.id == 23) {
                                                                        for (var x = 0; x < dates23.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates23[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs23.push(latlng);
                                                                                    test = 23;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs23.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs23.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 24) {
                                                                        for (var x = 0; x < dates24.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates24[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs24.push(latlng);
                                                                                    test = 24;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs24.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs24.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 26) {
                                                                        for (var x = 0; x < dates26.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates26[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs26.push(latlng);
                                                                                    test = 26;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs26.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs26.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }

                                                                    }
                                                                    if (feature.properties.id == 31) {
                                                                        for (var x = 0; x < dates32.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates32[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs32.push(latlng);
                                                                                    test = 32;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs32.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs32.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 33) {
                                                                        for (var x = 0; x < dates33.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates33[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs33.push(latlng);
                                                                                    test = 33;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs33.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs33.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 34) {
                                                                        for (var x = 0; x < dates34.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates34[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs34.push(latlng);
                                                                                    test = 34;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs34.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs34.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }

                                                                    }
                                                                    if (feature.properties.id == 35) {
                                                                        for (var x = 0; x < dates35.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates35[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs35.push(latlng);
                                                                                    test = 35;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs35.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs35.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                    if (feature.properties.id == 36) {
                                                                        for (var x = 0; x < dates36.length; x++) {
                                                                            if ((day1 + '/' + month1 + '/' + year1) == dates36[x]) {
                                                                                if (checktime < new Date(month1 + '/' + day1 + '/' + year1 + ' ' + feature.properties.time2).getTime()) {
                                                                                    latlngs36.push(latlng);
                                                                                    test = 36;
                                                                                    return L.marker(latlng, {icon: icon1,keyboard:false, alt:'map marker'})
                                                                                } else {
                                                                                    latlngs36.push(latlng);
                                                                                    return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                                }
                                                                            } else {
                                                                                latlngs36.push(latlng);
                                                                                return L.marker(latlng, {keyboard:false, alt:'map marker'})
                                                                            }
                                                                        }
                                                                    }
                                                                }
                                                            }).addTo(map);



                                                            var librarieslayer = L.geoJson(libraries, {
                                                                onEachFeature: function (feature, layer) {
                                                                    var popcontent = '<a href="' + feature.properties.url + '">' + feature.properties.name + '</a>';
                                                                    layer.bindPopup(popcontent);
                                                                },
                                                                pointToLayer: function (feature, latlng) {
                                                                    return L.marker(latlng, {icon: icon3,keyboard:false, alt:'map marker'})
                                                                }
                                                            });
                                                            $('.leaflet-label.leaflet-zoom-animated.leaflet-label-right').hide();

                                                            map.on('zoomend', function () {
                                                                if (map.getZoom() < 14) {
                                                                    $('.leaflet-label.leaflet-zoom-animated.leaflet-label-right').hide();

                                                                }
                                                                if (map.getZoom() > 13) {
                                                                    $('.leaflet-label.leaflet-zoom-animated.leaflet-label-right').show();

                                                                }
                                                            });


                                                            $('.leaflet-marker-pane').find('img[src$="https://api.tiles.mapbox.com/v3/marker/pin-s-library+FF1B08.png"]').css('opacity', '0.5');

                                                            //var duration = [];
                                                            //for (var y = 0; y < polyline[test]._latlngs.length; y++){
                                                            //    duration[y] = 2000;
                                                            //}
                                                            //
                                                            //var icon2 = L.MakiMarkers.icon({icon: "bus", color: "#257eca", size: "s"});
                                                            //
                                                            //var myMovingMarker = L.Marker.movingMarker(polyline[test]._latlngs.reverse(),
                                                            //        duration,{icon: icon2, loop:true}).addTo(map);
                                                            ////...
                                                            //myMovingMarker.start();
                                                            ////map.fitBounds(polyline[test].getBounds());


                                                            var legend = L.control({position: 'bottomright'});

                                                            legend.onAdd = function (map) {

                                                                var div = L.DomUtil.create('div', 'info legend');

                                                                // loop through our density intervals and generate a label with a colored square for each interval

                                                                div.innerHTML +=
                                                                    '<image alt="legend icon" src="http://s.northlincs.gov.uk/scripts/northlincs/mobile_library/image/marker1.png">' + "Today's Library Stops" + '<br>' +
                                                                    '<image alt="legend icon" src="http://s.northlincs.gov.uk/scripts/northlincs/mobile_library/image/marker2.png">' + 'Mobile Library Stops';


                                                                return div;
                                                            };

                                                            legend.addTo(map);


                                                            var overlayMaps = {
                                                                "Public Libraries": librarieslayer,
                                                            };

                                                            L.control.layers(null, overlayMaps, {collapsed: false, position:'bottomright'}).addTo(map);
															
															$('.leaflet-control-layers-list').append('<input type="submit" value="display public libraries" style="display:none;">');
															
															map.on('click',function(){
																map.closePopup();
															});
															nlc_boundarylayer.on('click',function(){
																map.closePopup();
															});
															
															
															
														
															});
                                                    });
                                                });
                                            });
                                        });
                                    });
                                });
                            });
                        });

                    });
                });
            });
        });
    });
});


function wireupautocomplete() {

    jQuery(function () {
        nlc_wkt = 'ME';
        jQuery("#city").autocomplete({
            source: function (request, response) {
                $.ajax({
                    url: "//map.northlincs.gov.uk/getdata.aspx?callback=?&type=jsonp&service=LocationSearch&RequestType=LocationSearch&pagesize=100&startnum=1",

                    dataType: "jsonp",
                    location: request.term,
                    data: {
                        location: request.term

                    },
                    success: function (data) {
                        //alert(data.total);
//console.log(data);
                        if (data.data.length == 0) {

                            response({label: 'No results found'});


                        } else {
							if(data.count > 15){
								data1 = new Array(1);
								data1.Results = data.Results.slice(0,20);
								data = data1;
							}

                            response($.map(data.data, function (item) {


                                uprnlabel = item[0];
                                label = item[7];
                                street = item[2];
                                town = item[3];
                                value = "";
                                frank = item[4];
                                frank1 = item[5];


                                return {
                                    uprnlabel: item[0],
                                    label: item[7],
                                    street: item[2],
                                    town: item[3],
                                    value: "",
                                    frank: item[4],
                                    frank1: item[5]

                                };

                            }));
                        }
                    }
                });
            },
            minLength: 2,
            select: function (event, ui) {
				
				var firstprojection = '+proj=tmerc +lat_0=49 +lon_0=-2 +k=0.9996012717 +x_0=400000 +y_0=-100000 +ellps=airy +datum=OSGB36 +units=m +no_defs';
				var secondprojection = '+title=WGS 84 (long/lat) +proj=longlat +ellps=WGS84 +datum=WGS84 +units=degrees';
				var coords = proj4(firstprojection,secondprojection,[frank,frank1]);
				var latlng = coords.toString();
				latlng1 = latlng.split(",");
				latlng1[1] = latlng1[1] - 0.0005318;
				latlng1[0] = latlng1[0] - 0.0017653;
															
                var searchgeojson = {
                    "type": "FeatureCollection",
                    "crs": {
                        "type": "name",
                        "properties": {"name": "urn:ogc:def:crs:EPSG::27700"}
                    },

                    "features": [
                        {
                            "type": "Feature",
                            "properties": {},
                            "geometry": {
                                "type": "Point",
                                "coordinates": [latlng1[0], latlng1[1]]
                            }
                        }]
                };
                searchlayer = L.geoJson(searchgeojson, {
                    pointToLayer: function (feature, latlng) {
                        matt = latlng;
                        return L.marker(latlng)
                    }
                }).addTo(mat);
                mat.setView(matt,15);
                
            },
            open: function () {
                $(this).removeClass("ui-corner-all").addClass("ui-corner-top");
            },
            close: function () {
                $(this).removeClass("ui-corner-top").addClass("ui-corner-all");
            }
        });
    });
}

$("#parishselect").change(function () {
    
    cparish = $("#parishselect").val();
    for(var y = 0;y < library.features.length;y++){
        if (cparish == library.features[y].properties.name){
            
			next_stop = getnextstop(library.features[y].properties.route_no);
            $('#parishselect').after('<p>' + '<strong>Location: </strong>' + library.features[y].properties.addr + '<strong>   Day: </strong>' + library.features[y].properties.day + '<strong>   Time: </strong>' + library.features[y].properties.time + '<strong>   Next stop: </strong>' + next_stop + '</p>')
        }
    }
});

function getnextstop(g){
	
	var textdate = getrouteno(g);
	if(textdate[0].length == 1){textdate[0] = 0 + textdate[0];}
	var textdatea = textdate[0] + '/' + textdate[1] + '/' + textdate[2];
	
	
	return textdatea;
				
}

function getrouteno(d){
		switch (d) { 
			case 11: 
				return dates11[0].split('/');
			case 12: 
				return dates12[0].split('/');
			case 13: 
				return dates13[0].split('/');
			case 14: 
				return dates14[0].split('/');
			case 15: 
				return dates15[0].split('/');
			case 16: 
				return dates16[0].split('/');
			case 21: 
				return dates22[0].split('/');
			case 23: 
				return dates23[0].split('/');
			case 24: 
				return dates24[0].split('/');
			case 25: 
				return dates26[0].split('/');
			case 31: 
				return dates32[0].split('/');
			case 33: 
				return dates33[0].split('/');
			case 34: 
				return dates34[0].split('/');
			case 35: 
				return dates35[0].split('/');
			case 36: 
				return dates36[0].split('/');
			default:
				return dates11[0].split('/');
		}
	}
	
	function getrouteno1(d){
		switch (d) { 
			case 11: 
				return dates11[1].split('/');
			case 12: 
				return dates12[1].split('/');
			case 13: 
				return dates13[1].split('/');
			case 14: 
				return dates14[1].split('/');
			case 15: 
				return dates15[1].split('/');
			case 16: 
				return dates16[1].split('/');
			case 21: 
				return dates22[1].split('/');
			case 23: 
				return dates23[1].split('/');
			case 24: 
				return dates24[1].split('/');
			case 26: 
				return dates26[1].split('/');
			case 31: 
				return dates32[1].split('/');
			case 33: 
				return dates33[1].split('/');
			case 34: 
				return dates34[1].split('/');
			case 35: 
				return dates35[1].split('/');
			case 36: 
				return dates36[1].split('/');
			default:
				return dates11[1].split('/');
		}
	}
	
	
	
	
	
//mat.setMaxBounds(mat.getBounds());
