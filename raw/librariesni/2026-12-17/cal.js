function events(week1Start, week1End, week2Start, week2End, week3Start, week3End, week4Start, week4End) {
    var calendarEl = document.getElementById('calendar');

    var numberOfWeeks = 2;
    if (week4Start.length > 0 && week4End.length > 0) {
        numberOfWeeks = 4;
    } else if (week3Start.length > 0 && week3End.length > 0) {
        numberOfWeeks = 3;
    }

    var eventsArray = [
        {
            title: 'Week 1',
            classNames: ['week-1'],
            rrule: {
                freq: 'weekly',
                interval: numberOfWeeks,
                byweekday: ["mo"],
                dtstart: week1Start,
                until: week1End
            },
            duration: "120:00"
        },
        {
            title: 'Week 2',
            classNames: ['week-2'],
            rrule: {
                freq: 'weekly',
                interval: numberOfWeeks,
                byweekday: ["mo"],
                dtstart: week2Start,
                until: week2End
            },
            duration: "120:00"
        }
    ];

    if (numberOfWeeks == 3) {
        eventsArray.push({
            title: 'Week 3',
            classNames: ['week-3'],
            rrule: {
                freq: 'weekly',
                interval: numberOfWeeks,
                byweekday: ["mo"],
                dtstart: week3Start,
                until: week3End
            },
            duration: "120:00"
        });
    } else if (numberOfWeeks == 4) {
        eventsArray.push({
            title: 'Week 3',
            classNames: ['week-3'],
            rrule: {
                freq: 'weekly',
                interval: numberOfWeeks,
                byweekday: ["mo"],
                dtstart: week3Start,
                until: week3End
            },
            duration: "120:00"
        });

        eventsArray.push({
            title: 'Week 4',
            classNames: ['week-4'],
            rrule: {
                freq: 'weekly',
                interval: numberOfWeeks,
                byweekday: ["mo"],
                dtstart: week4Start,
                until: week4End
            },
            duration: "120:00"
        });
    }


  var calendar = new FullCalendar.Calendar(calendarEl, {
        contentHeight:"auto",
        handleWindowResize:true,
        themeSystem:'bootstrap4',
        datesSet: function(currentView){
		var minDate = Date.now();
		var view = calendar.view;
		// Past
		if (minDate >= view.currentStart && minDate <= view.currentEnd) {
			$(".fc-prev-button").prop('disabled', true); 
			$(".fc-prev-button").addClass('fc-state-disabled'); 
		}
		else {
			$(".fc-prev-button").removeClass('fc-state-disabled'); 
			$(".fc-prev-button").prop('disabled', false); 
		}
	
	},
        validRange: {
    start: 'nowDate'
  },
      events: eventsArray
  });

  calendar.render();
}