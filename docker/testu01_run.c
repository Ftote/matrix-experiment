/* Runs TestU01 Rabbit or Alphabit on a binary file.
   usage: testu01_run rabbit|alphabit FILE NBITS */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "bbattery.h"
int main(int argc, char **argv) {
    if (argc != 4) { fprintf(stderr, "usage: %s rabbit|alphabit FILE NBITS\n", argv[0]); return 2; }
    double nb = atof(argv[3]);
    if (strcmp(argv[1], "rabbit") == 0) bbattery_RabbitFile(argv[2], nb);
    else if (strcmp(argv[1], "alphabit") == 0) bbattery_AlphabitFile(argv[2], nb);
    else { fprintf(stderr, "unknown battery\n"); return 2; }
    return 0;
}
